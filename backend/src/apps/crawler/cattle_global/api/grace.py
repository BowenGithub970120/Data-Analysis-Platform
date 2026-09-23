"""GRACE API 路由 — 地下水储量数据查询。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.grace_handler import GraceHandler
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/grace", tags=["GRACE"])


def _get_handler() -> GraceHandler:
    """懒加载 GRACE Handler。"""
    db_path = settings.DB_PATHS.get("grace", "")
    return GraceHandler(source_db_path=db_path)


@router.get("/regions", response_model=ApiResponse[dict[str, Any]])
async def get_grace_regions() -> dict[str, Any]:
    """获取已采集的牧区列表。"""
    handler = _get_handler()
    result = handler.get_regions()
    return ApiResponse(success=True, data={"regions": result})


@router.get("/series", response_model=ApiResponse[dict[str, Any]])
async def get_tws_series(
    region: str | None = Query(None, description="牧区过滤"),
    start_date: str | None = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
) -> dict[str, Any]:
    """查询 TWS 异常时序数据。

    TWS (Terrestrial Water Storage) 异常值单位：cm 等效水柱高。
    正数 = 水量多于常年，负数 = 水量少于常年（干旱）。
    """
    handler = _get_handler()
    result = handler.get_tws_series(
        region=region,
        start_date=start_date,
        end_date=end_date,
    )
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "查询失败"), data=result)
    return ApiResponse(success=True, data=result)


@router.get("/summary", response_model=ApiResponse[dict[str, Any]])
async def get_tws_summary() -> dict[str, Any]:
    """获取 TWS 汇总统计（各牧区最新值 + 12月均值）。"""
    handler = _get_handler()
    result = handler.get_tws_summary()
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "查询失败"), data=result)
    return ApiResponse(success=True, data=result)


@router.get("/trend/{region}", response_model=ApiResponse[dict[str, Any]])
async def get_tws_trend(
    region: str,
    months: int = Query(60, ge=3, le=120, description="分析月份数"),
) -> dict[str, Any]:
    """计算 TWS 趋势（线性回归斜率）。

    正斜率 = 地下水恢复中，负斜率 = 地下水持续消耗。
    """
    handler = _get_handler()
    result = handler.get_tws_trend(region=region, months=months)
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "查询失败"), data=result)
    return ApiResponse(success=True, data=result)
