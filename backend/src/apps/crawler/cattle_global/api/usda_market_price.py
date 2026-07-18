"""USDA 市场价格 API —— FastAPI 路由。

提供 USDA AMS LMPRS 价格数据的查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.usda_market_price_handler import (
    USDAMarketPriceHandler,
    USDAMarketPriceQuery,
)
from backend.src.apps.crawler.cattle_global.models.usda_market_price import (
    USDAMarketPriceResponse,
)

router = APIRouter(tags=["USDA 市场价格"])

_usda_handler = USDAMarketPriceHandler()


@router.get("/years")
async def get_years() -> ApiResponse[list[int]]:
    """返回 usda_lmprs_prices 表中有数据的所有年份（升序）。"""
    result = _usda_handler.handle_get_years()
    return ApiResponse(success=True, data=result["data"])


@router.get("/report-types")
async def get_report_types() -> ApiResponse[list[str]]:
    """返回所有可用的 report_type（去重、排序）。"""
    result = _usda_handler.handle_get_report_types()
    return ApiResponse(success=True, data=result["data"])


@router.get("/prices")
async def get_prices(
    start_year: int = Query(..., description="起始年份（含）"),
    end_year: int = Query(..., description="结束年份（含）"),
    report_types: str | None = Query(None, description="逗号分隔的 report_type，如 'Slaughter Steers,Choice Cutout'"),
) -> ApiResponse[USDAMarketPriceResponse]:
    """查询指定年份范围内的 USDA 市场价格。

    自动进行 $/cwt → 元/kg 单位转换。
    """
    types_list: list[str] | None = None
    if report_types:
        types_list = [t.strip() for t in report_types.split(",") if t.strip()]

    result = _usda_handler.handle_get_prices(
        USDAMarketPriceQuery(
            start_year=start_year,
            end_year=end_year,
            report_types=types_list,
        )
    )
    return ApiResponse(success=True, data=result["data"])
