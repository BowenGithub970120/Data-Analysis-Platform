"""10 国供需平衡表 API 路由(2026-07-11 新增)

按"方案 A(统一 4 段结构)其他国家按中国逻辑"实现:
  - 10 国(US/BR/AR/UY/AU/NZ/EU/IN/MX/RU)数据来自 USDA FAS PS&D
  - 中国单独走公式引擎(ChinaBeefSection,见 /global/china/*)

端点(父 router 前缀 /api/v1/cattle-global):
  GET /global/balance-sheet/countries     → 10 国列表(ISO + 中文名)
  GET /global/balance-sheet/{code}        → 单国多年×双层结构(牛肉层 + 派生 + yoy + 校验)

返回结构(单国):
  {
    country: {code, name, isEU},
    years: [2020, 2021, ...],
    beef: [BalanceSheetRecord dict, ...],          // 牛肉层(千吨 CWE)
    indicators: [{year, self_sufficiency, ...}],   // 派生指标
    yoy: [{year, production_yoy, ...}],            // yoy 同比
    validation: [{year, valid, supply_diff, ...}], // 恒等式校验
    source: 'USDA FAS PS&D',
    note: '...' (graceful degradation 状态)
  }
"""

from __future__ import annotations

import logging
import os
from typing import Any

from fastapi import APIRouter, HTTPException

from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet import (
    ISO_TO_COUNTRY,
    Country,
    DataSource,
    build_balance_sheet_from_psd,
    compute_yoy,
    derive_indicators,
    validate_balance,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/global/balance-sheet", tags=["global-balance-sheet"])


@router.get("/countries")
async def list_balance_sheet_countries() -> dict[str, Any]:
    """10 国列表(供前端 global-target-countries 共享)"""
    return {
        "countries": [{"code": code, "name": country.value} for code, country in ISO_TO_COUNTRY.items()],
        "source": "USDA FAS PS&D",
    }


@router.get("/{country_code}")
async def get_balance_sheet(country_code: str) -> dict[str, Any]:
    """单国供需平衡表(多年×双层)。

    数据流:
      1. build_balance_sheet_from_psd(code)  → 从 PS&D 拉 5 指标 + 补 beginning_stocks
      2. derive_indicators(records)           → 自给率/进口依存度/出口占比/库存消费比
      3. compute_yoy(records)                 → 8 字段 yoy
      4. validate_balance(record)             → 恒等式校验

    Args:
        country_code: ISO 2-letter 代码 (US/BR/AR/UY/AU/NZ/EU/IN/MX/RU)

    Raises:
        HTTPException 404: 未知国家代码
    """
    iso = country_code.upper()
    if iso not in ISO_TO_COUNTRY:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown country code '{country_code}'. Valid: {sorted(ISO_TO_COUNTRY.keys())}",
        )

    country = ISO_TO_COUNTRY[iso]
    is_eu = country == Country.EU

    # 1. 检查 API key
    api_key = os.environ.get("USDA_FAS_API_KEY", "").strip()

    if not api_key:
        return {
            "country": {"code": iso, "name": country.value, "isEU": is_eu},
            "years": [],
            "beef": [],
            "indicators": [],
            "yoy": [],
            "validation": [],
            "source": "USDA FAS PS&D",
            "note": (
                "USDA_FAS_API_KEY 未配置。请到 https://api.fas.usda.gov/ 申请 key 后,"
                "在 backend/.env.local 添加 USDA_FAS_API_KEY=xxx 并重启服务。"
            ),
            "configured": False,
        }

    # 2. 拉取并组装 BalanceSheet
    try:
        bs = build_balance_sheet_from_psd(iso)
    except Exception as exc:
        logger.exception("BalanceSheet %s: build failed: %s", iso, exc)
        raise HTTPException(
            status_code=502,
            detail=f"USDA PS&D API call failed for {iso}: {exc}",
        ) from exc

    if not bs.records:
        return {
            "country": {"code": iso, "name": country.value, "isEU": is_eu},
            "years": [],
            "beef": [],
            "indicators": [],
            "yoy": [],
            "validation": [],
            "source": "USDA FAS PS&D",
            "note": "API 已调用但返回空数据。请检查 USDA_FAS_API_KEY 是否有效,或该国数据是否在 PS&D 中。",
            "configured": True,
        }

    # 3. 计算派生指标 + yoy + 校验
    indicators = derive_indicators(bs.records)
    yoy = compute_yoy(bs.records)
    validation = [validate_balance(r) for r in bs.records]

    years = sorted({r.year for r in bs.records})

    return {
        "country": {"code": iso, "name": country.value, "isEU": is_eu},
        "years": [str(y) for y in years],
        "beef": [r.to_dict() for r in bs.records],
        "indicators": indicators,
        "yoy": yoy,
        "validation": validation,
        "source": DataSource.USDA_PSD.value,
        "note": None,
        "configured": True,
    }
