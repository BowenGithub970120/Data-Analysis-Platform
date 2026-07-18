"""国内散养肉牛成本收益 —— API 路由。

提供 RESTful 接口：
  GET /api/v1/cattle-global/cost-benefit — 返回解析后的完整数据

数据源：同花顺 iFinD 导出的 Excel 文件（49 个指标 × 19 年）。
使用单例模式缓存解析结果，避免每次请求都重新读取 Excel。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.cost_benefit_handler import (
    CostBenefitHandler,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["成本收益"])

_cost_benefit_handler = CostBenefitHandler()


# ━━━ 路由 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/cost-benefit")
async def get_cost_benefit() -> ApiResponse[dict[str, Any]]:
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
    result = _cost_benefit_handler.handle()

    if not result["success"]:
        error_msg = result.get("error", "解析数据失败")
        status_code = 404 if "not found" in str(error_msg).lower() else 500
        raise HTTPException(status_code=status_code, detail=error_msg)

    return ApiResponse(success=True, data=result["data"])
