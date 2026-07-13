"""国内散养肉牛成本收益 —— API 路由。

提供 RESTful 接口：
  GET /api/v1/cattle-global/cost-benefit — 返回解析后的完整数据

数据源：同花顺 iFinD 导出的 Excel 文件（49 个指标 × 19 年）。
使用单例模式缓存解析结果，避免每次请求都重新读取 Excel。
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException

from backend.src.apps.crawler.cattle_global.infrastructure.services.cost_benefit_config import (
    CATEGORY_MAP,
    CATEGORY_NAMES,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.cost_benefit_parser import (
    CostBenefitParser,
    ParseResult,
)

logger = logging.getLogger(__name__)

# ━━━ 常量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

EXCEL_PATH = Path(r"C:\Users\Scarcity\Desktop\牛肉-国内.xlsx")

router = APIRouter(tags=["成本收益"])

# ━━━ 单例缓存 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_cache: ParseResult | None = None
_cache_lock = threading.Lock()


def _get_parse_result() -> ParseResult:
    """获取解析结果（带线程安全缓存）。

    首次调用时解析 Excel 并缓存，后续调用直接返回缓存结果。
    """
    global _cache
    if _cache is not None:
        return _cache

    with _cache_lock:
        # 双重检查锁定
        if _cache is not None:
            return _cache

        if not EXCEL_PATH.exists():
            raise FileNotFoundError(f"Excel 文件不存在: {EXCEL_PATH}")

        parser = CostBenefitParser()
        _cache = parser.parse(EXCEL_PATH)
        logger.info(
            "成本收益数据缓存已初始化: %d 行, %d 指标, %d 年",
            len(_cache.rows),
            _cache.indicator_count,
            len(_cache.years),
        )

    return _cache


# ━━━ 路由 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/cost-benefit")
async def get_cost_benefit() -> dict:
    """获取国内散养肉牛成本收益完整数据。

    返回格式:
    {
        "years": [2006, 2007, ...],
        "categories": {
            "costSummary": {"name": "成本收益汇总", "indicators": [...]},
            "materialCost": {"name": "每头物质与服务费用", "indicators": [...]},
            "laborCost": {"name": "每头人工成本", "indicators": [...]},
            "profitCalc": {"name": "每头利润计算", "indicators": [...]}
        },
        "data": [
            {"year": 2024, "category": "costSummary", "indicator": "主产品产量",
             "value": 123.45, "unit": "公斤"},
            ...
        ]
    }
    """
    try:
        result = _get_parse_result()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("解析成本收益数据失败")
        raise HTTPException(status_code=500, detail=f"解析数据失败: {exc}") from exc

    # 构建 categories 映射
    categories: dict[str, dict] = {}
    for cat_key, cat_name in CATEGORY_NAMES.items():
        indicators = CATEGORY_MAP.get(cat_key, [])
        categories[cat_key] = {
            "name": cat_name,
            "indicators": [{"name": name, "unit": unit} for name, unit, _col in indicators],
        }

    # 构建 data 列表
    data = [
        {
            "year": row.year,
            "category": row.category,
            "indicator": row.indicator_name,
            "value": round(row.value, 2) if row.value is not None else None,
            "unit": row.unit,
        }
        for row in result.rows
    ]

    return {
        "years": result.years,
        "categories": categories,
        "data": data,
    }
