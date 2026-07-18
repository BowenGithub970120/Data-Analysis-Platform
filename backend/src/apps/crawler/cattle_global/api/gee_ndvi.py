"""GEE NDVI API 路由 — 植被指数数据查询。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.gee_ndvi_handler import GeeNdviHandler

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/gee-ndvi", tags=["GEE NDVI"])


def _get_handler() -> GeeNdviHandler:
    """懒加载 GEE NDVI Handler。"""
    db_path = settings.DB_PATHS.get("gee_ndvi", "")
    return GeeNdviHandler(source_db_path=db_path)


@router.get("/regions", response_model=ApiResponse[dict[str, Any]])
async def get_ndvi_regions() -> dict[str, Any]:
    """获取已采集的牧区列表。"""
    handler = _get_handler()
    result = handler.get_regions()
    return ApiResponse(success=True, data={"regions": result})


@router.get("/series", response_model=ApiResponse[dict[str, Any]])
async def get_ndvi_series(
    region: str | None = Query(None, description="牧区过滤（如 brazil_cerrado）"),
    start_date: str | None = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
) -> dict[str, Any]:
    """查询 NDVI 时序数据。

    返回指定牧区的 NDVI/EVI/土壤湿度/蒸散发 历史数据。
    """
    handler = _get_handler()
    result = handler.get_ndvi_series(
        region=region,
        start_date=start_date,
        end_date=end_date,
    )
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "查询失败"), data=result)
    return ApiResponse(success=True, data=result)


@router.get("/anomaly", response_model=ApiResponse[dict[str, Any]])
async def get_ndvi_anomaly(
    region: str | None = Query(None, description="牧区过滤"),
    months: int = Query(12, ge=1, le=60, description="最近月份数"),
) -> dict[str, Any]:
    """查询 NDVI 距平数据。

    距平 > 0 = 植被好于常年，< 0 = 植被差于常年。
    """
    handler = _get_handler()
    result = handler.get_ndvi_anomaly(region=region, months=months)
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "查询失败"), data=result)
    return ApiResponse(success=True, data=result)


@router.get("/summary", response_model=ApiResponse[dict[str, Any]])
async def get_ndvi_summary() -> dict[str, Any]:
    """获取 NDVI 汇总统计（各牧区最新值 + 30日均值）。"""
    handler = _get_handler()
    result = handler.get_ndvi_summary()
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "查询失败"), data=result)
    return ApiResponse(success=True, data=result)
