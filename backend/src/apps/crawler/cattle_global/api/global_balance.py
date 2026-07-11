"""全球供需平衡表 API 路由(2026-07-11 新增)

为 cattle-global 'global' tab 提供数据:
- USDA FAS PS&D (Production, Supply & Distribution) 多年×7 国×5 指标
- 中国专属: 公式引擎驱动的牛肉供需平衡表(2021-2029E)
  (中国 PS&D 字段由公式引擎计算,不直接走 PS&D API)

端点(父 router 前缀 /api/v1/cattle-global):
  GET /global/balance                       → 7 国供需平衡表(USDA PS&D)
  GET /global/balance/countries             → 7 国列表
  GET /global/balance/metrics               → 5 指标定义(production/imports/exports/consumption/stocks)
  GET /global/balance/country/{code}        → 单国多年×5 指标数据(4 段 deep dive)
  GET /global/china/years                   → 中国平衡表年度列表
  GET /global/china/table-data              → 中国 4 段公式表(对应 BalanceTable)
  GET /global/china/kpi                     → 中国最新年度 KPI 卡片

USDA PS&D 部分:
  通过新增 usda_psd_adapter + usda_psd_collector 调用 USDA FAS PS&D Online API
  (https://api.fas.usda.gov/api/psd/),需要 USDA_FAS_API_KEY 环境变量。
  无 key 时优雅降级(返回空 data,前端显示"暂无数据"+ 引导用户配置 key)。

中国部分:
  公式引擎已从 C:\\Users\\Scarcity\\Desktop\\projects\\backend\\services\\ 迁移,
  见 infrastructure.services.china_beef_calculator / china_beef_inputs。
"""

from __future__ import annotations

import logging
import os
from typing import Any

from fastapi import APIRouter, HTTPException

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_psd import (
    PSD_ATTRIBUTES_OF_INTEREST,
    fetch_usda_psd_all_countries,
    pivot_psd_to_5metrics,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YEARS as CHINA_YEARS,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    calculate_all as china_calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    BASE_INPUTS as CHINA_BASE_INPUTS,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/global", tags=["Cattle Global 全球供需"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# USDA PS&D — 全球供需平衡表(骨架版,等待 adapter 实现)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 7 国平衡表覆盖范围(与 cattle-global 9 tab 国家范围一致,去掉 brazil/argentina 单国 tab)
GLOBAL_COUNTRIES: list[dict[str, str]] = [
    {"code": "US", "name": "美国", "tabName": "usa"},
    {"code": "BR", "name": "巴西", "tabName": "brazil"},
    {"code": "AR", "name": "阿根廷", "tabName": "argentina"},
    {"code": "UY", "name": "乌拉圭", "tabName": "uruguay"},
    {"code": "AU", "name": "澳大利亚", "tabName": "australia"},
    {"code": "NZ", "name": "新西兰", "tabName": "new_zealand"},
    {"code": "CN", "name": "中国", "tabName": "china"},
]

# 平衡表核心指标(USDA PS&D 5 指标,从 usda_psd.PSD_ATTRIBUTES_OF_INTEREST 映射)
GLOBAL_METRICS: list[dict[str, str]] = [
    {
        "code": key,
        "name": meta["name_zh"],
        "unit": "千吨 (CWE)",
        "color": meta["color"],
    }
    for key, meta in PSD_ATTRIBUTES_OF_INTEREST.items()
]

# USDA PS&D 年份范围(2010 历史 + 5 年预测 = 当前 2026 → 2030E)
GLOBAL_YEARS: list[str] = [
    "2010",
    "2011",
    "2012",
    "2013",
    "2014",
    "2015",
    "2016",
    "2017",
    "2018",
    "2019",
    "2020",
    "2021",
    "2022",
    "2023",
    "2024",
    "2025",
    "2026E",
    "2027E",
    "2028E",
    "2029E",
    "2030E",
]


@router.get("/balance")
async def get_global_balance() -> dict[str, Any]:
    """获取 7 国供需平衡表(USDA FAS PS&D 5 指标)。

    数据源:api.fas.usda.gov/api/psd/(需要 USDA_FAS_API_KEY 环境变量)。
    无 key / API 失败时:返回空 data + note,前端显示"暂无数据"空态 + 引导配置。

    Returns:
        {
            years: ['2010', ..., '2030E'],
            countries: [{code, name, tabName}, ...],
            metrics: [{code, name, unit, color}, ...],
            data: {countryCode: {metricCode: {year: value, ...}, ...}, ...},
            source: 'USDA FAS PS&D',
            note: '...' (含降级状态)
        }
    """
    # 1. 检查 API key
    api_key = os.environ.get("USDA_FAS_API_KEY", "").strip()

    if not api_key:
        note = (
            "USDA_FAS_API_KEY 未配置。访问 https://api.fas.usda.gov/ 申请 key 后,"
            "在 backend/.env.local 添加 USDA_FAS_API_KEY=xxx 并重启服务。当前返回空数据。"
        )
        logger.warning("USDA PSD /global/balance: %s", note)
        return {
            "years": GLOBAL_YEARS,
            "countries": GLOBAL_COUNTRIES,
            "metrics": GLOBAL_METRICS,
            "data": {c["code"]: {m["code"]: {} for m in GLOBAL_METRICS} for c in GLOBAL_COUNTRIES},
            "source": "USDA FAS PS&D",
            "note": note,
            "configured": False,
        }

    # 2. 拉取 7 国 PS&D 数据(失败时优雅降级)
    try:
        country_data = fetch_usda_psd_all_countries()
    except Exception as exc:
        logger.exception("USDA PSD /global/balance: fetch failed: %s", exc)
        return {
            "years": GLOBAL_YEARS,
            "countries": GLOBAL_COUNTRIES,
            "metrics": GLOBAL_METRICS,
            "data": {c["code"]: {m["code"]: {} for m in GLOBAL_METRICS} for c in GLOBAL_COUNTRIES},
            "source": "USDA FAS PS&D",
            "note": f"API 调用失败:{exc}",
            "configured": True,
        }

    # 3. 转换为 5 指标 × 年度嵌套字典
    data: dict[str, dict[str, dict[int, float | None]]] = {}
    countries_with_data: list[str] = []
    for iso, df in country_data.items():
        pivoted = pivot_psd_to_5metrics(df)
        if any(pivoted.values()):
            countries_with_data.append(iso)
        data[iso] = pivoted

    # 4. 汇总年份范围(从实际数据中提取)
    all_years: set[int] = set()
    for pivoted in data.values():
        for metric_data in pivoted.values():
            all_years.update(metric_data.keys())
    years_sorted = sorted(all_years)

    # 如果没有拉取到任何数据,使用预定义年份范围
    year_strings = [str(y) for y in years_sorted] if years_sorted else GLOBAL_YEARS

    note = None
    if not countries_with_data:
        note = "USDA_FAS_API_KEY 已配置但 API 返回空数据,请检查 key 是否有效,或 USDA PS&D 网络是否可达。"

    return {
        "years": year_strings,
        "countries": GLOBAL_COUNTRIES,
        "metrics": GLOBAL_METRICS,
        "data": data,
        "source": "USDA FAS PS&D",
        "note": note,
        "configured": True,
        "countriesWithData": countries_with_data,
    }


@router.get("/balance/country/{country_code}")
async def get_global_balance_country(country_code: str) -> dict[str, Any]:
    """获取单国多年×5 指标数据(4 段 deep dive 视图)。

    路径参数:
        country_code: ISO 国家代码(US/BR/AR/UY/AU/NZ/CN)

    Returns:
        {
            country: {code, name},
            years: ['2020', '2021', ...],
            metrics: [...],
            data: {metricCode: {year: value, ...}, ...},
            source: 'USDA FAS PS&D',
            note: '...'
        }
    """
    iso = country_code.upper()
    valid_codes = {c["code"] for c in GLOBAL_COUNTRIES}
    if iso not in valid_codes:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown country code '{country_code}'. Valid: {sorted(valid_codes)}",
        )

    api_key = os.environ.get("USDA_FAS_API_KEY", "").strip()
    country_meta = next(c for c in GLOBAL_COUNTRIES if c["code"] == iso)

    if not api_key:
        return {
            "country": country_meta,
            "years": [],
            "metrics": GLOBAL_METRICS,
            "data": {m["code"]: {} for m in GLOBAL_METRICS},
            "source": "USDA FAS PS&D",
            "note": "USDA_FAS_API_KEY 未配置,无法获取 PS&D 数据。",
            "configured": False,
        }

    try:
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_psd import (
            fetch_usda_psd_country,
        )

        df = fetch_usda_psd_country(iso)
        pivoted = pivot_psd_to_5metrics(df)

        # 汇总年份
        all_years: set[int] = set()
        for metric_data in pivoted.values():
            all_years.update(metric_data.keys())
        year_strings = [str(y) for y in sorted(all_years)]

        return {
            "country": country_meta,
            "years": year_strings,
            "metrics": GLOBAL_METRICS,
            "data": pivoted,
            "source": "USDA FAS PS&D",
            "note": None if any(pivoted.values()) else "API 已调用但返回空数据。",
            "configured": True,
        }
    except Exception as exc:
        logger.exception("USDA PSD /balance/country/%s: %s", iso, exc)
        raise HTTPException(
            status_code=502,
            detail=f"USDA PS&D API call failed for {iso}: {exc}",
        ) from exc


@router.get("/balance/countries")
async def get_global_countries() -> dict[str, Any]:
    """返回 7 国列表(含 tab 映射,用于在 cattle-global menu 中跳转)。"""
    return {"countries": GLOBAL_COUNTRIES}


@router.get("/balance/metrics")
async def get_global_metrics() -> dict[str, Any]:
    """返回平衡表指标定义(用于前端 KPI 卡片和图例)。"""
    return {"metrics": GLOBAL_METRICS}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 中国专属 — 公式引擎驱动的 4 段平衡表
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _build_china_table_data() -> dict[str, Any]:
    """构建中国 4 段公式表数据(对应前端 BalanceTable 渲染)。

    4 段:
      - theoreticalCycle: 理论产能循环(期初存栏→理论新生犊牛→理论屠宰→理论期末存栏)
      - excessCulling:    多余淘汰测算(理论新生量与实际差额→多余淘汰比例)
      - endingInventory:  期末存栏(实际屠宰量、实际期末存栏、yoy 变化)
      - supplyDemand:     牛肉供需测算(产量、进口、总供给、消费、供需缺口)
    """
    calc = china_calculate_all(CHINA_BASE_INPUTS)

    def v(year: str, val: float) -> tuple[str, float]:
        return (year, val)

    def build(entries: list[tuple[str, float]]) -> dict[str, float]:
        return dict(entries)

    # ── 段 1: 理论产能循环 ──
    theoretical_cycle = [
        {
            "label": "期初存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "其中:奶用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "其中:肉用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "其中:育肥公牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, CHINA_BASE_INPUTS[y].期初育肥公牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "理论新生犊牛(奶用母牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论新生犊牛奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 奶用母牛存栏 × 55%",
        },
        {
            "label": "直接淘汰量(E*10%)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].直接淘汰量奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论新生犊牛(奶) × 10%",
        },
        {
            "label": "小母牛(补充奶用母牛存栏)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小母牛补充奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(奶) - 直接淘汰量(奶)) × 50%",
        },
        {
            "label": "小公牛(转为育肥公牛存栏)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小公牛转育肥奶用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(奶) - 直接淘汰量(奶)) × 50%",
        },
        {
            "label": "理论新生犊牛(肉用母牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论新生犊牛肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 肉用母牛存栏 × 100%",
        },
        {
            "label": "直接淘汰量",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].直接淘汰量肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论新生犊牛(肉) × 10%",
        },
        {
            "label": "小母牛(补肉用母牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小母牛补肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(肉) - 直接淘汰量(肉)) × 50%",
        },
        {
            "label": "小公牛(补育肥公牛)",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].小公牛补育肥肉用) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= (理论新生犊牛(肉) - 直接淘汰量(肉)) × 50%",
        },
        {
            "label": "理论新生犊牛总量",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论新生犊牛总量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 小母牛(奶) + 小公牛(奶) + 小母牛(肉) + 小公牛(肉)",
        },
        {
            "label": "理论奶用母牛淘汰",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论奶用母牛淘汰) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 奶用母牛存栏 × 20%",
        },
        {
            "label": "理论肉用母牛淘汰",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论肉用母牛淘汰) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 肉用母牛存栏 × 25%",
        },
        {
            "label": "理论育肥公牛出栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论育肥公牛出栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 育肥公牛存栏 × 65%",
        },
        {
            "label": "理论总屠宰量",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论总屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论奶用淘汰 + 理论肉用淘汰 + 理论育肥出栏",
        },
        {
            "label": "理论期末奶用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 期初奶用 + 小母牛(奶) - 理论奶用淘汰",
        },
        {
            "label": "理论期末肉用母牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 期初肉用 + 小母牛(肉) - 理论肉用淘汰",
        },
        {
            "label": "理论期末育肥公牛存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末育肥公牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 期初育肥 + 小公牛(奶) + 小公牛(肉) - 理论育肥出栏",
        },
        {
            "label": "理论期末总存栏",
            "category": "理论产能循环",
            "data": build([v(y, calc[y].理论期末总存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末奶用 + 理论期末肉用 + 理论期末育肥",
        },
    ]

    # ── 段 2: 多余淘汰测算 ──
    excess_culling = [
        {
            "label": "实际新生犊牛量",
            "category": "多余淘汰测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际新生犊牛量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "多余犊牛淘汰(理论新生量与实际差额)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余犊牛淘汰) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论新生犊牛总量 - 实际新生犊牛量",
        },
        {
            "label": "多余淘汰比例(犊牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例犊牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余犊牛淘汰 / (期初奶用 + 期初肉用)",
        },
        {
            "label": "多余奶用母牛屠宰量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余奶用母牛屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末奶用(本年) - 期初奶用(下一年)",
        },
        {
            "label": "多余淘汰比例(奶用母牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例奶用母牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余奶用母牛屠宰量 / 期初奶用存栏",
        },
        {
            "label": "多余肉用母牛屠宰量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余肉用母牛屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末肉用(本年) - 期初肉用(下一年)",
        },
        {
            "label": "多余淘汰比例(肉用母牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例肉用母牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余肉用母牛屠宰量 / 期初肉用存栏",
        },
        {
            "label": "多余育肥公牛屠宰量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余育肥公牛屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末育肥(本年) - 多余犊牛淘汰 - 期初育肥(下一年)",
        },
        {
            "label": "多余淘汰比例(育肥公牛)",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰比例育肥公牛) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= 多余育肥公牛屠宰量 / 期初育肥存栏",
        },
        {
            "label": "多余淘汰总量",
            "category": "多余淘汰测算",
            "data": build([v(y, calc[y].多余淘汰总量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 多余奶用 + 多余肉用 + 多余育肥",
        },
    ]

    # ── 段 3: 期末存栏 ──
    ending_inventory = [
        {
            "label": "损失量(千头,USDA)",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].损失量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(USDA)",
        },
        {
            "label": "净损失(损失量-净进口量)",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].净损失) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "实际总屠宰量",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际总屠宰量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论总屠宰量 + 多余淘汰总量 - 净损失",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际总屠宰量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末存栏",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 理论期末总存栏 - 多余淘汰总量 - 多余犊牛淘汰",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末存栏yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末奶用母牛存栏",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际期末奶用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末奶用yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末肉用母牛存栏",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际期末肉用母牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末肉用yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "实际期末育肥公牛存栏",
            "category": "期末存栏",
            "data": build([v(y, CHINA_BASE_INPUTS[y].实际期末育肥公牛存栏) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "期末存栏",
            "data": build([v(y, calc[y].实际期末育肥yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
    ]

    # ── 段 4: 牛肉供需测算 ──
    supply_demand = [
        {
            "label": "总屠宰量(千头)",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].总屠宰量千头) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "胴体重(kg/头)",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].胴体重) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(kg/头)",
        },
        {
            "label": "牛肉总产量",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].牛肉总产量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 总屠宰量 × 胴体重 / 1000",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].牛肉总产量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "进口量",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].进口量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].进口量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "总供给",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].总供给) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": True,
            "formula": "= 牛肉总产量 + 进口量",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].总供给yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "出口量",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].出口量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "国内消费量",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].国内消费量) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数",
        },
        {
            "label": "yoy",
            "category": "牛肉供需测算",
            "data": build([v(y, calc[y].国内消费量yoy or 0) for y in CHINA_YEARS]),
            "isPercent": True,
            "isCalculated": True,
            "formula": "= (本年 - 上年) / 上年",
        },
        {
            "label": "供需缺口",
            "category": "牛肉供需测算",
            "data": build([v(y, CHINA_BASE_INPUTS[y].供需缺口) for y in CHINA_YEARS]),
            "isPercent": False,
            "isCalculated": False,
            "formula": "输入参数(分析师估算)",
        },
    ]

    return {
        "years": CHINA_YEARS,
        "theoreticalCycle": theoretical_cycle,
        "excessCulling": excess_culling,
        "endingInventory": ending_inventory,
        "supplyDemand": supply_demand,
    }


@router.get("/china/years")
async def get_china_years() -> dict[str, Any]:
    """返回中国平衡表年度列表(2021-2029E, 9 个年度)。"""
    return {"years": CHINA_YEARS}


@router.get("/china/table-data")
async def get_china_table_data() -> dict[str, Any]:
    """返回中国 4 段公式表(对应前端 BalanceTable 渲染)。

    Returns:
        {
            years: ['2021', ..., '2029E'],
            theoreticalCycle: [...],
            excessCulling: [...],
            endingInventory: [...],
            supplyDemand: [...]
        }
    """
    return _build_china_table_data()


@router.get("/china/kpi")
async def get_china_kpi() -> dict[str, Any]:
    """返回中国最新年度 KPI 卡片数据(2029E)。"""
    calc = china_calculate_all(CHINA_BASE_INPUTS)
    latest = CHINA_YEARS[-1]
    c = calc[latest]
    inp = CHINA_BASE_INPUTS[latest]
    return {
        "latestYear": latest,
        "实际期末存栏": c.实际期末存栏,
        "实际总屠宰量": c.实际总屠宰量,
        "牛肉总产量": c.牛肉总产量,
        "进口量": inp.进口量,
        "总供给": c.总供给,
        "供需缺口": inp.供需缺口,
    }
