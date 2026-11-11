"""
量化绩效分析 API 路由
=====================

层级：Router 层（依赖注入模式）
业务逻辑委托给 PerformanceService 层。
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService, get_performance_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.schemas.profit import (
    AdvancedAttributionRequest,
    BacktestCompareRequest,
    FactorExposureRequest,
    PerformanceRequest,
    RollingMetricsRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/performance", tags=["量化绩效分析"], dependencies=[Depends(get_current_user)]
)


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


@router.post("/compare")
async def compare_backtests(body: BacktestCompareRequest):
    """多回测对比：按 id 批量取回测记录，返回统一指标结构。

    数据来源 `backtest_history`（生产回测唯一写读路径）。缺失的 id 会被忽略，
    响应里的 `missing` 字段回吐未命中的 id，便于前端给出提示。
    """
    from backend.src.db.backtest_history import get_history_by_ids

    try:
        result = get_history_by_ids(body.backtest_ids)
    except Exception as e:  # noqa: BLE001
        logger.error(f"compare_backtests error: {e}", exc_info=True)
        raise HTTPException(500, f"回测对比失败: {e}") from e

    items = []
    for r in result["list"]:
        trades = r.get("trades") or []
        # 前端 BacktestComparisonItem 结构；name 取策略名，symbol 取标的代码
        items.append(
            {
                "id": r.get("id"),
                "name": r.get("strategyName") or r.get("strategyId") or r.get("id"),
                "strategy_name": r.get("strategyName"),
                "strategy_id": r.get("strategyId"),
                "symbol": r.get("stockCode") or "",
                "start_date": r.get("startDate") or "",
                "end_date": r.get("endDate") or "",
                "created_at": r.get("createdAt") or "",
                "metrics": {
                    "total_return": r.get("totalReturn"),
                    "annual_return": r.get("annualReturn"),
                    "sharpe_ratio": r.get("sharpeRatio"),
                    "max_drawdown": r.get("maxDrawdown"),
                    "win_rate": r.get("winRate"),
                    "profit_loss_ratio": r.get("profitLossRatio"),
                    "calmar_ratio": r.get("calmarRatio"),
                    "total_trades": len(trades) if isinstance(trades, list) else 0,
                },
                "equity_curve": r.get("equityCurve") or [],
            }
        )

    # V0.2 遗留 D5：total/missing 与 data 同级回吐，前端走 createRawApi 拿完整信封
    return {
        "data": items,
        "total": result.get("total", len(items)),
        "missing": result.get("missing", []),
    }


@router.get("/summary")
async def get_performance_summary(backtest_id: str):
    """绩效摘要（按单条回测 ID）— 绩效分析页顶部指标卡的数据源。

    数据来源同样是 `backtest_history`：回测落库时已算好核心指标，这里只做读取与组装，
    不做二次计算也不臆造指标值。
    """
    from backend.src.db.backtest_history import get_history_by_ids

    try:
        result = get_history_by_ids([backtest_id])
    except Exception as e:  # noqa: BLE001
        logger.error(f"get_performance_summary error: {e}", exc_info=True)
        raise HTTPException(500, f"绩效摘要获取失败: {e}") from e

    rows = result.get("list") or []
    if not rows:
        raise HTTPException(404, f"回测记录不存在: {backtest_id}")

    r = rows[0]
    trades = r.get("trades") or []
    return {
        "id": r.get("id"),
        "name": r.get("strategyName") or r.get("id"),
        "symbol": r.get("stockCode") or "",
        "start_date": r.get("startDate") or "",
        "end_date": r.get("endDate") or "",
        "total_return": r.get("totalReturn"),
        "annual_return": r.get("annualReturn"),
        "sharpe_ratio": r.get("sharpeRatio"),
        "max_drawdown": r.get("maxDrawdown"),
        "win_rate": r.get("winRate"),
        "profit_loss_ratio": r.get("profitLossRatio"),
        "calmar_ratio": r.get("calmarRatio"),
        "total_trades": len(trades) if isinstance(trades, list) else 0,
        "equity_curve": r.get("equityCurve") or [],
        # V0.2 遗留 #3：/summary 裸 dict 也带命中统计，口径与 /compare 一致
        "total": result.get("total", len(rows)),
        "missing": result.get("missing", []),
    }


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
