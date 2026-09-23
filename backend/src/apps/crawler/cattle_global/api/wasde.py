"""WASDE API 路由 — USDA 月度供需报告数据查询。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.wasde_handler import WasdeHandler
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/wasde", tags=["WASDE"])


def _get_handler() -> WasdeHandler:
    """懒加载 WASDE Handler。"""
    db_path = settings.DB_PATHS.get("wasde", settings.DB_PATHS.get("grain_futures", ""))
    return WasdeHandler(source_db_path=db_path)


@router.get("/commodities", response_model=ApiResponse[dict[str, Any]])
async def get_wasde_commodities() -> dict[str, Any]:
    """获取 WASDE 已采集的品种列表。"""
    handler = _get_handler()
    result = handler.get_commodities()
    return ApiResponse(success=True, data={"commodities": result})


@router.get("/metrics/{commodity}", response_model=ApiResponse[dict[str, Any]])
async def get_wasde_metrics(commodity: str) -> dict[str, Any]:
    """获取指定品种的指标列表。"""
    handler = _get_handler()
    result = handler.get_metrics(commodity)
    return ApiResponse(success=True, data={"commodity": commodity, "metrics": result})


@router.get("/data", response_model=ApiResponse[dict[str, Any]])
async def get_wasde_data(
    commodity: str | None = Query(None, description="品种过滤（Corn, Soybeans, Soybean Meal, Wheat）"),
    metric: str | None = Query(None, description="指标过滤（Production, Ending Stocks 等）"),
    start_date: str | None = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
) -> dict[str, Any]:
    """查询 WASDE 供需数据。

    返回指定品种和指标的历史供需预估数据。
    """
    handler = _get_handler()
    result = handler.get_wasde_data(
        commodity=commodity,
        metric=metric,
        start_date=start_date,
        end_date=end_date,
    )
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "查询失败"), data=result)
    return ApiResponse(success=True, data=result)


@router.get("/stock-to-use/{commodity}", response_model=ApiResponse[dict[str, Any]])
async def get_stock_to_use(commodity: str) -> dict[str, Any]:
    """计算库存消费比（Stock-to-Use Ratio）。

    库存消费比 = Ending Stocks / Domestic Consumption，
    是衡量供需紧张程度的核心指标。低于 10% 通常意味着供应紧张。
    """
    handler = _get_handler()
    result = handler.get_stock_to_use(commodity)
    if not result["success"]:
        return ApiResponse(success=False, error=result.get("error", "计算失败"), data=result)
    return ApiResponse(success=True, data=result)
