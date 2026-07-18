"""中国牛肉供需平衡表 API 路由(2026-07 重构,替代旧 global_balance.py)

为中国 cattle-global 'global' tab 提供数据:
- 公式引擎驱动的牛肉供需平衡表(2021-2029)
  (中国 PS&D 字段由公式引擎计算,不直接走 PS&D API)

端点(父 router 前缀 /api/v1/cattle-global):
  GET /china/years                   → 中国平衡表年度列表
  GET /china/table-data              → 中国 4 段公式表(对应 BalanceTable)
  GET /china/kpi                     → 中国最新年度 KPI 卡片

中国部分:
  公式引擎已从 C:\\Users\\Scarcity\\Desktop\\projects\\backend\\services\\ 迁移,
  见 infrastructure.services.china_beef_calculator / china_beef_inputs。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse

from backend.src.apps.crawler.cattle_global.application.handlers.china_beef_handler import (
    ChinaBeefConfigUpdate,
    ChinaBeefHandler,
)


class ConfigUpdateRequest(BaseModel):
    """中国平衡表配置更新请求体。

    所有字段可选：只更新传入的字段，未传入的保持不变。
    """

    theoreticalCullRates: dict[str, dict[str, float]] | None = None
    forecastGrowthRates: dict[str, dict[str, float]] | None = None
    carcassWeights: dict[str, float] | None = None


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/china", tags=["Cattle Global 中国供需"])

_china_handler = ChinaBeefHandler()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 中国专属 — 公式引擎驱动的 4 段平衡表 (委托 ChinaBeefHandler)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/years")
async def get_china_years() -> ApiResponse[dict[str, Any]]:
    """返回中国平衡表年度列表(2021-2029, 9 个年度)。"""
    result = _china_handler.handle_years()
    return ApiResponse(success=result["success"], data=result["data"])


@router.get("/table-data")
async def get_china_table_data() -> ApiResponse[dict[str, Any]]:
    """返回中国 4 段公式表(对应前端 BalanceTable 渲染)。

    Returns:
        {
            years: ['2010', ..., '2029'],
            forecastStartYear: '2025',
            theoreticalCycle: [...],
            excessCulling: [...],
            endingInventory: [...],
            supplyDemand: [...]
        }
    """
    result = _china_handler.handle_table_data()
    return ApiResponse(success=result["success"], data=result["data"])


@router.get("/kpi")
async def get_china_kpi() -> ApiResponse[dict[str, Any]]:
    """返回中国最新年度 KPI 卡片数据(2029)。"""
    result = _china_handler.handle_kpi()
    return ApiResponse(success=result["success"], data=result["data"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 配置管理 — 可热更新的参数 API (委托 ChinaBeefHandler)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/config")
async def get_china_config() -> ApiResponse[dict[str, Any]]:
    """返回中国平衡表所有可配置参数（理论淘汰比率 + 多余淘汰比例 + 预测增长率）。"""
    result = _china_handler.handle_get_config()
    return ApiResponse(success=result["success"], data=result["data"])


@router.put("/config")
async def update_china_config(body: ConfigUpdateRequest) -> ApiResponse[dict[str, Any]]:
    """热更新中国平衡表配置参数（内存更新，不持久化到文件）。

    只更新传入的字段；未传入的字段保持不变。
    更新后立即生效 — 下一次 /china/table-data 调用将使用新参数。
    """
    result = _china_handler.handle_update_config(
        ChinaBeefConfigUpdate(
            theoretical_cull_rates=body.theoreticalCullRates,
            forecast_growth_rates=body.forecastGrowthRates,
            carcass_weights=body.carcassWeights,
        )
    )
    return ApiResponse(success=result["success"], data=result["data"])
