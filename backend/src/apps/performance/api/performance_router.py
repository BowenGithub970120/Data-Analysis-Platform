"""
量化绩效分析 API 路由
=====================

层级：Router 层（依赖注入模式）
业务逻辑委托给 PerformanceService 层。
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService, get_performance_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.schemas.profit import (
    AdvancedAttributionRequest,
    FactorExposureRequest,
    PerformanceRequest,
    RollingMetricsRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/performance", tags=["量化绩效分析"], dependencies=[Depends(get_current_user)])


@router.post("/report")
async def compute_performance_report(
    body: PerformanceRequest,
    service: PerformanceService = Depends(get_performance_service),
):
    """生成完整绩效报告（7 类 Tear Sheet + 全量指标）。"""
    try:
        result = service.compute_report(body)
        return {"data": result}
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904
    except Exception as e:
        logger.error(f"compute_performance_report error: {e}", exc_info=True)
        raise HTTPException(500, f"绩效计算失败: {e}")  # noqa: B904


@router.post("/rolling")
async def compute_rolling(
    body: RollingMetricsRequest,
    service: PerformanceService = Depends(get_performance_service),
):
    """仅计算滚动窗口指标（轻量接口）。"""
    try:
        result = service.compute_rolling(body)
        return {"data": result}
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904
    except Exception as e:
        logger.error(f"compute_rolling error: {e}", exc_info=True)
        raise HTTPException(500, f"滚动指标计算失败: {e}")  # noqa: B904


@router.post("/factor-exposure")
async def compute_factor_exp(
    body: FactorExposureRequest,
    service: PerformanceService = Depends(get_performance_service),
):
    """计算因子暴露分析。"""
    try:
        result = service.compute_factor_exposure(body)
        return {"data": result}
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904
    except Exception as e:
        logger.error(f"compute_factor_exposure error: {e}", exc_info=True)
        raise HTTPException(500, f"因子分析失败: {e}")  # noqa: B904


@router.post("/capacity")
async def compute_capacity(
    body: AdvancedAttributionRequest,
    service: PerformanceService = Depends(get_performance_service),
):
    """计算策略容量与市场吸收度。"""
    try:
        result = service.compute_capacity(body)
        return {"data": result}
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904
    except Exception as e:
        logger.error(f"compute_capacity error: {e}", exc_info=True)
        raise HTTPException(500, f"容量分析失败: {e}")  # noqa: B904


@router.post("/round-trip")
async def compute_round_trip(
    body: AdvancedAttributionRequest,
    service: PerformanceService = Depends(get_performance_service),
):
    """计算 Round Trip 交易闭环分析。"""
    try:
        result = service.compute_round_trip(body)
        return {"data": result}
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904
    except Exception as e:
        logger.error(f"compute_round_trip error: {e}", exc_info=True)
        raise HTTPException(500, f"Round Trip 分析失败: {e}")  # noqa: B904


@router.post("/attribution")
async def compute_attribution(
    body: AdvancedAttributionRequest,
    service: PerformanceService = Depends(get_performance_service),
):
    """计算轻量绩效归因。"""
    try:
        result = service.compute_attribution(body)
        return {"data": result}
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904
    except Exception as e:
        logger.error(f"compute_attribution error: {e}", exc_info=True)
        raise HTTPException(500, f"归因分析失败: {e}")  # noqa: B904


@router.post("/metrics")
async def compute_metrics_only(
    body: RollingMetricsRequest,
    service: PerformanceService = Depends(get_performance_service),
):
    """仅计算全量绩效指标（不含图表）。"""
    try:
        result = service.compute_metrics_only(body)
        return {"data": result}
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904
    except Exception as e:
        logger.error(f"compute_metrics_only error: {e}", exc_info=True)
        raise HTTPException(500, f"指标计算失败: {e}")  # noqa: B904
