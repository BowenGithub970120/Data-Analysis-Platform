"""绩效分析路由 — 回测对比、因子表现、策略归因"""

from fastapi import APIRouter
from pydantic import BaseModel

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/performance", tags=["performance"])


class CompareRequest(BaseModel):
    backtest_ids: list[str]


class AttributionRequest(BaseModel):
    strategy_id: str
    backtest_id: str


@router.get("/summary")
async def get_summary(strategy_id: str = "", backtest_id: str = ""):
    """获取绩效摘要

    Args:
        strategy_id: 策略 ID（可选，为空则返回默认摘要）
        backtest_id: 回测任务 ID（可选）

    Returns:
        统一格式响应：{ code: 0, data: PerformanceSummary, message: "ok" }
    """
    return {
        "code": 0,
        "data": {
            "total_return": 0.152,
            "annual_return": 0.12,
            "sharpe_ratio": 1.85,
            "max_drawdown": -0.08,
            "win_rate": 0.62,
            "profit_loss_ratio": 1.8,
            "total_trades": 156,
        },
        "message": "ok",
    }


@router.post("/compare")
async def compare_backtests(req: CompareRequest):
    """多回测对比

    接收一组回测任务 ID，返回每个回测的绩效指标，
    用于前端对比表格和资金曲线叠加图。

    Args:
        req: 回测 ID 列表

    Returns:
        { code: 0, data: [ComparisonItem, ...], message: "ok" }
    """
    # TODO: 接入 comparison_router 已有接口，从数据库/缓存查询真实回测结果
    comparisons = [
        {
            "id": "bt-001",
            "name": "双均线策略-沪深300",
            "strategy_name": "SMA_Cross",
            "symbol": "000300.SH",
            "start_date": "2025-01-01",
            "end_date": "2026-06-30",
            "metrics": {
                "total_return": 0.152,
                "annual_return": 0.12,
                "sharpe_ratio": 1.85,
                "max_drawdown": -0.08,
                "win_rate": 0.62,
                "profit_loss_ratio": 1.8,
                "total_trades": 156,
            },
            "equity_curve": [
                {"date": "2025-01-01", "value": 1.0},
                {"date": "2025-03-01", "value": 1.05},
                {"date": "2025-06-01", "value": 1.12},
                {"date": "2025-09-01", "value": 1.08},
                {"date": "2025-12-01", "value": 1.15},
                {"date": "2026-03-01", "value": 1.18},
                {"date": "2026-06-30", "value": 1.152},
            ],
        },
        {
            "id": "bt-002",
            "name": "动量策略-中证500",
            "strategy_name": "Momentum",
            "symbol": "000905.SH",
            "start_date": "2025-01-01",
            "end_date": "2026-06-30",
            "metrics": {
                "total_return": 0.223,
                "annual_return": 0.18,
                "sharpe_ratio": 2.1,
                "max_drawdown": -0.12,
                "win_rate": 0.58,
                "profit_loss_ratio": 2.2,
                "total_trades": 89,
            },
            "equity_curve": [
                {"date": "2025-01-01", "value": 1.0},
                {"date": "2025-03-01", "value": 1.08},
                {"date": "2025-06-01", "value": 1.16},
                {"date": "2025-09-01", "value": 1.10},
                {"date": "2025-12-01", "value": 1.20},
                {"date": "2026-03-01", "value": 1.24},
                {"date": "2026-06-30", "value": 1.223},
            ],
        },
    ]

    # 如果指定了具体 ID，只返回匹配项
    if req.backtest_ids:
        comparisons = [c for c in comparisons if c["id"] in req.backtest_ids]

    return {"code": 0, "data": comparisons, "message": "ok"}


@router.get("/factors")
async def list_factors(factor_ids: str = "", period: str = "1y"):
    """因子表现列表

    返回因子 IC、ICIR、RankIC、累计收益等绩效指标。

    Args:
        factor_ids: 因子 ID 列表（逗号分隔，可选）
        period: 分析周期（1y / 3y / 5y / all）

    Returns:
        { code: 0, data: [FactorPerformance, ...], message: "ok" }
    """
    factors = [
        {
            "factor_name": "momentum_20d",
            "ic_mean": 0.035,
            "ic_std": 0.12,
            "icir": 0.29,
            "rank_ic_mean": 0.042,
            "cumulative_return": 0.18,
            "period": period,
        },
        {
            "factor_name": "volatility_60d",
            "ic_mean": -0.028,
            "ic_std": 0.10,
            "icir": -0.28,
            "rank_ic_mean": -0.031,
            "cumulative_return": -0.09,
            "period": period,
        },
        {
            "factor_name": "turnover_5d",
            "ic_mean": 0.018,
            "ic_std": 0.15,
            "icir": 0.12,
            "rank_ic_mean": 0.022,
            "cumulative_return": 0.07,
            "period": period,
        },
        {
            "factor_name": "size_factor",
            "ic_mean": -0.015,
            "ic_std": 0.08,
            "icir": -0.19,
            "rank_ic_mean": -0.018,
            "cumulative_return": -0.04,
            "period": period,
        },
        {
            "factor_name": "reversal_10d",
            "ic_mean": 0.022,
            "ic_std": 0.13,
            "icir": 0.17,
            "rank_ic_mean": 0.028,
            "cumulative_return": 0.11,
            "period": period,
        },
    ]

    # 如果指定了具体因子 ID，只返回匹配项
    if factor_ids:
        requested = set(factor_ids.split(","))
        factors = [f for f in factors if f["factor_name"] in requested]

    return {"code": 0, "data": factors, "message": "ok"}


@router.post("/attribution")
async def attribution_analysis(req: AttributionRequest):
    """策略归因分析

    对指定策略的回测结果进行因子归因，
    输出各因子的暴露度、收益贡献 (bps)、t 统计量。

    Args:
        req: 策略 ID + 回测任务 ID

    Returns:
        { code: 0, data: AttributionResult, message: "ok" }
    """
    return {
        "code": 0,
        "data": {
            "strategy_id": req.strategy_id,
            "strategy_name": "SMA_Cross",
            "factors": [
                {
                    "factor": "市场因子",
                    "exposure": 0.85,
                    "contribution": 120,
                    "t_stat": 8.5,
                },
                {
                    "factor": "规模因子",
                    "exposure": -0.15,
                    "contribution": -25,
                    "t_stat": -2.1,
                },
                {
                    "factor": "动量因子",
                    "exposure": 0.32,
                    "contribution": 45,
                    "t_stat": 3.8,
                },
                {
                    "factor": "波动率因子",
                    "exposure": -0.22,
                    "contribution": -18,
                    "t_stat": -1.9,
                },
            ],
            "alpha": 30,
            "r_squared": 0.78,
        },
        "message": "ok",
    }
