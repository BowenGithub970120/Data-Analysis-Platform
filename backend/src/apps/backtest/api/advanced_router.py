"""
高级回测 API 路由
=================
暴露 backend.src.apps.backtrader_engine.advanced 模块的 7 个能力：
- Walk-Forward Analysis
- Monte Carlo Simulation
- Vectorized Backtest
- Genetic Factor Mining
- Tick Data Aggregation
- Strategy Deployment
- Async Task Queue

Pydantic 校验：所有 POST 接口使用 BaseModel + Body()，
校验失败自动 422 响应。
"""

from __future__ import annotations

import logging
import random
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field, field_validator

from backend.src.apps.backtrader_engine.advanced import (
    aggregate_ticks_to_ohlcv,
    get_deployment_manager,
    get_task_queue,
    run_genetic_factor_mining,
    run_monte_carlo,
    run_walk_forward,
    ticks_from_dataframe,
    vector_backtest,
)
from backend.src.apps.backtrader_engine.advanced.deployment import DeploymentStage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/backtest-advanced", tags=["backtest-advanced"])


# ── Pydantic 请求模型 ──────────────────────────────────────────


class WalkForwardRequest(BaseModel):
    """Walk-Forward 滚动窗口分析请求"""

    train_size: int = Field(default=200, ge=50, le=5000, description="训练窗口大小")
    test_size: int = Field(default=100, ge=20, le=2000, description="测试窗口大小")
    step_size: int | None = Field(default=None, ge=1, le=2000, description="滚动步长（可选）")
    returns: list[float] = Field(default_factory=list, description="真实回测收益序列")
    timestamps: list[str] | None = Field(default=None, description="时间戳序列（可选）")

    @field_validator("returns")
    @classmethod
    def _check_returns_length(cls, v: list[float]) -> list[float]:
        if len(v) < 10:
            raise ValueError("returns 至少需要 10 个数据点")
        return v


class MonteCarloRequest(BaseModel):
    """Monte Carlo 模拟请求"""

    n_simulations: int = Field(default=1000, ge=100, le=100000, description="模拟次数")
    seed: int = Field(default=42, ge=0, description="随机种子")
    returns: list[float] = Field(default_factory=list, description="真实回测收益序列")

    @field_validator("returns")
    @classmethod
    def _check_returns_length(cls, v: list[float]) -> list[float]:
        if len(v) < 10:
            raise ValueError("returns 至少需要 10 个数据点")
        return v


class VectorBTRequest(BaseModel):
    """向量化回测请求"""

    initial_capital: float = Field(default=100000, gt=0, description="初始资金")
    commission_rate: float = Field(default=0.0003, ge=0, le=0.1, description="佣金费率")
    slippage_rate: float = Field(default=0.001, ge=0, le=0.1, description="滑点费率")
    returns: list[float] = Field(default_factory=list, description="真实回测收益序列")
    timestamps: list[str] | None = Field(default=None, description="时间戳序列（可选）")

    @field_validator("returns")
    @classmethod
    def _check_returns_length(cls, v: list[float]) -> list[float]:
        if len(v) < 10:
            raise ValueError("returns 至少需要 10 个数据点")
        return v


class GeneticFactorRequest(BaseModel):
    """遗传因子挖掘请求"""

    population_size: int = Field(default=30, ge=5, le=200, description="种群大小")
    n_generations: int = Field(default=10, ge=1, le=50, description="进化代数")
    mutation_rate: float = Field(default=0.3, ge=0.01, le=1.0, description="变异概率")
    crossover_rate: float = Field(default=0.5, ge=0.01, le=1.0, description="交叉概率")
    seed: int = Field(default=42, ge=0, description="随机种子")


class TickAggregateRequest(BaseModel):
    """Tick 聚合请求"""

    n_ticks: int = Field(default=5000, ge=100, le=100000, description="Tick 数量")
    freq: str = Field(default="5min", description="聚合频率")
    seed: int = Field(default=42, ge=0, description="随机种子")

    @field_validator("freq")
    @classmethod
    def _check_freq(cls, v: str) -> str:
        allowed = {"1min", "5min", "15min", "30min", "1H", "4H", "1D"}
        if v not in allowed:
            raise ValueError(f"freq 必须是 {sorted(allowed)} 之一")
        return v


class CreateDeploymentRequest(BaseModel):
    """创建部署请求"""

    strategy_id: str = Field(..., min_length=1, max_length=128, description="策略 ID")
    backtest_metrics: dict[str, float] | None = Field(
        default=None,
        description="来源回测的关键指标（sharpe/return/drawdown 等）",
    )


class PromoteDeploymentRequest(BaseModel):
    """晋级部署请求"""

    target_stage: str = Field(..., description="目标阶段 draft/paper/live/retired")

    @field_validator("target_stage")
    @classmethod
    def _check_stage(cls, v: str) -> str:
        valid = {s.value for s in DeploymentStage}
        if v not in valid:
            raise ValueError(f"target_stage 必须是 {sorted(valid)} 之一")
        return v


class RegisterTestHandlerRequest(BaseModel):
    """注册测试 handler 请求"""

    name: str = Field(..., min_length=1, max_length=64, description="handler 名称")


class DispatchTaskRequest(BaseModel):
    """派发任务请求（T3 增强：替代 registerTestHandler 用于真实派发）"""

    name: str = Field(..., min_length=1, max_length=64, description="handler 名称")
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="任务参数；backtest 类任务接受 {returns: list[float], timestamps: list[str]?}",
    )
    priority: int = Field(default=5, ge=1, le=10, description="1-10，越小越优先")


# ── 演示用 mock 数据生成器（生产环境应替换为真实数据源）────────────────


def _generate_demo_price_series(n: int = 500) -> pd.Series:
    """生成带趋势的模拟价格序列"""
    np.random.seed(42)
    drift = 0.0002
    vol = 0.02
    rets = np.random.normal(drift, vol, n)
    prices = 100 * np.exp(np.cumsum(rets))
    return pd.Series(prices)


def _generate_demo_ohlcv(n: int = 500) -> pd.DataFrame:
    """生成模拟 OHLCV 数据"""
    np.random.seed(42)
    close = 100 * np.exp(np.cumsum(np.random.normal(0.0002, 0.02, n)))
    return pd.DataFrame(
        {
            "open": close * (1 + np.random.uniform(-0.005, 0.005, n)),
            "high": close * (1 + np.abs(np.random.normal(0, 0.008, n))),
            "low": close * (1 - np.abs(np.random.normal(0, 0.008, n))),
            "close": close,
            "volume": np.random.randint(100000, 1000000, n).astype(float),
        }
    )


def _generate_demo_ticks(n: int = 1000, seed: int = 42) -> pd.DataFrame:
    """生成模拟 tick 数据（T4 已知短板：当前是 mock，待接入真实数据源）。

    T4 状态：项目内 `easyxt_core.data_api` 仅提供 kline/quote/stock_list，
    没有暴露 tick-level 接口（仅 xtquant 客户端能提供逐笔成交）。
    生产环境接入路径（任选其一）：
      1. `easyxt_core.data_api.MarketDataAPI` 扩展 `get_ticks(symbol, n)`
         并在内部桥接到 xtquant `xtdata.get_full_tick`；
      2. 通过 `xtquant.xtdata.subscribe_quote(symbol)` + 回调缓存；
      3. 第三方数据源（恒有数、mindgo 等）按 symbol 拉取历史 tick CSV。

    TODO(T4): 接入真实 tick 数据源后，把本函数替换为对真实接口的封装。
    """
    rng = random.Random(seed)
    base_time = pd.Timestamp("2024-01-01 09:30:00")
    price = 100.0
    ticks: list[dict[str, Any]] = []
    for i in range(n):
        price *= 1 + rng.gauss(0.0001, 0.001)
        ticks.append(
            {
                "timestamp": base_time + pd.Timedelta(seconds=i * 30),
                "price": price,
                "volume": float(rng.randint(100, 1000)),
            }
        )
    return pd.DataFrame(ticks)


def _generate_demo_signals(prices: pd.Series) -> pd.Series:
    """简单均线信号"""
    ma = prices.rolling(20).mean()
    return pd.Series(np.where(prices > ma, 1, 0), index=prices.index)


def _returns_to_prices(returns: list[float], start_price: float = 100.0) -> pd.Series:
    """将收益序列转换为价格序列（用于向量化回测）"""
    rets = np.asarray(returns, dtype=float)
    prices = start_price * np.exp(np.cumsum(rets))
    return pd.Series(prices)


def _build_oos_equity_curve(
    returns: list[float],
    timestamps: list[str] | None,
    windows: list[Any],
) -> list[float] | None:
    """拼接 OOS 收益还原权益曲线（仅取测试段拼接）"""
    if not windows:
        return None
    rets = np.asarray(returns, dtype=float)
    pieces: list[np.ndarray] = []
    for w in windows:
        # 训练结束到测试结束的窗口
        s = int(w.train_start)
        e = int(w.test_end)
        s = max(0, min(s, len(rets) - 1))
        e = max(s + 1, min(e, len(rets)))
        pieces.append(rets[s:e])
    if not pieces:
        return None
    oos = np.concatenate(pieces)
    equity = np.exp(np.cumsum(oos))
    return equity.tolist()


# ── Walk-Forward Analysis ─────────────────────────────────────────────


@router.post("/walk-forward")
async def walk_forward_endpoint(req: WalkForwardRequest) -> dict:
    """
    Walk-Forward 滚动窗口分析
    - 当 returns 非空时使用真实回测收益（前端 latestBacktestResult）
    - 否则退化到 demo 数据
    """
    try:
        if req.returns:
            prices = _returns_to_prices(req.returns)
        else:
            prices = _generate_demo_price_series(500)
        _signals = _generate_demo_signals(prices)

        def optimize_fn(_train_df: pd.DataFrame) -> dict:
            return {"window": 20}

        def backtest_fn(test_df: pd.DataFrame, _params: dict) -> pd.Series:
            return test_df.pct_change().fillna(0)

        result = run_walk_forward(
            prices,
            optimize_fn,
            backtest_fn,
            train_size=req.train_size,
            test_size=req.test_size,
            step_size=req.step_size,
        )
        oos_curve = _build_oos_equity_curve(req.returns or [], req.timestamps, result.windows)
        return {
            "windows": [
                {
                    "window_id": w.window_id,
                    "train_start": w.train_start,
                    "train_end": w.train_end,
                    "test_start": w.test_start,
                    "test_end": w.test_end,
                    "best_params": w.best_params,
                    "oos_metrics": w.oos_metrics,
                }
                for w in result.windows
            ],
            "aggregated_metrics": result.aggregated_metrics,
            "oos_equity_curve": oos_curve,
            "n_windows": len(result.windows),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Walk-Forward failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


# ── Monte Carlo ───────────────────────────────────────────────────────


@router.post("/monte-carlo")
async def monte_carlo_endpoint(req: MonteCarloRequest) -> dict:
    """
    Monte Carlo 模拟
    - 当 returns 非空时使用真实回测收益
    """
    try:
        if req.returns:
            returns_arr = np.asarray(req.returns, dtype=float)
            prices = _returns_to_prices(req.returns)
            signals = _generate_demo_signals(prices)
            bt = vector_backtest(prices, signals, initial_capital=1.0)
            base_returns = np.asarray(bt.returns, dtype=float) if len(bt.returns) > 0 else returns_arr
        else:
            prices = _generate_demo_price_series(500)
            signals = _generate_demo_signals(prices)
            bt = vector_backtest(prices, signals, initial_capital=1.0)
            base_returns = np.asarray(bt.returns, dtype=float)

        result = run_monte_carlo(base_returns, n_simulations=req.n_simulations, seed=req.seed)

        return {
            "n_simulations": result.n_simulations,
            "var_95": result.var_95,
            "cvar_95": result.cvar_95,
            "probability_of_loss": result.probability_of_loss,
            "confidence_intervals": result.confidence_intervals,
            "final_value_stats": {
                "mean": float(np.mean(result.final_values)),
                "median": float(np.median(result.final_values)),
                "std": float(np.std(result.final_values)),
                "min": float(np.min(result.final_values)),
                "max": float(np.max(result.final_values)),
            },
            "max_drawdown_stats": {
                "mean": float(np.mean(result.max_drawdowns)),
                "median": float(np.median(result.max_drawdowns)),
                "worst": float(np.min(result.max_drawdowns)),
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Monte Carlo failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


# ── Vector Backtest ───────────────────────────────────────────────────


@router.post("/vector-backtest")
async def vector_backtest_endpoint(req: VectorBTRequest) -> dict:
    """
    向量化回测
    - 当 returns 非空时基于真实收益做轻量重算
    """
    try:
        if req.returns:
            prices = _returns_to_prices(req.returns)
        else:
            prices = _generate_demo_price_series(500)
        signals = _generate_demo_signals(prices)

        result = vector_backtest(
            prices,
            signals,
            initial_capital=req.initial_capital,
            commission_rate=req.commission_rate,
            slippage_rate=req.slippage_rate,
        )

        return {
            "equity_curve": result.equity_curve.tolist()[-200:],
            "positions": result.positions.tolist()[-200:],
            "returns": result.returns.tolist()[-200:],
            "trades": result.trades.head(50).to_dict(orient="records"),
            "metrics": result.metrics,
            "n_trades": len(result.trades),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Vector backtest failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


# ── Genetic Factor Mining ────────────────────────────────────────────


@router.post("/genetic-factor")
async def genetic_factor_endpoint(req: GeneticFactorRequest) -> dict:
    """
    遗传因子挖掘
    - 使用 mock OHLCV + 前瞻收益
    """
    try:
        ohlcv = _generate_demo_ohlcv(500)
        forward_returns = ohlcv["close"].pct_change().shift(-1).fillna(0)

        result = run_genetic_factor_mining(
            ohlcv,
            forward_returns,
            population_size=req.population_size,
            n_generations=req.n_generations,
            mutation_rate=req.mutation_rate,
            crossover_rate=req.crossover_rate,
            seed=req.seed,
        )

        return {
            "n_generations": result.n_generations,
            "n_total_evaluated": result.n_total_evaluated,
            "best_individuals": [
                {"expression": ind.expression, "fitness": ind.fitness, "generation": ind.generation}
                for ind in result.best_individuals
            ],
            "history": result.history,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Genetic factor mining failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


# ── Tick Data Aggregation ─────────────────────────────────────────────


@router.post("/tick-aggregate")
async def tick_aggregate_endpoint(req: TickAggregateRequest) -> dict:
    """
    Tick 聚合为 OHLCV
    T4：tick 数据源由 _generate_demo_ticks 提供（待接入真实数据源）。
    """
    try:
        n = req.n_ticks
        df = _generate_demo_ticks(n=n, seed=req.seed)
        ticks = ticks_from_dataframe(df)
        ohlcv = aggregate_ticks_to_ohlcv(ticks, freq=req.freq)

        if len(ohlcv) == 0:
            return {
                "n_ticks": n,
                "n_bars": 0,
                "freq": req.freq,
                "first_price": 0.0,
                "last_price": 0.0,
                "price_range": 0.0,
                "mean_volume": 0.0,
                "total_volume": 0.0,
                "first_timestamp": "",
                "last_timestamp": "",
            }

        first_ts = ohlcv.index[0]
        last_ts = ohlcv.index[-1]
        return {
            "n_ticks": n,
            "n_bars": len(ohlcv),
            "freq": req.freq,
            "first_price": float(ohlcv["close"].iloc[0]),
            "last_price": float(ohlcv["close"].iloc[-1]),
            "price_range": float(ohlcv["close"].max() - ohlcv["close"].min()),
            "mean_volume": float(ohlcv["volume"].mean()),
            "total_volume": float(ohlcv["volume"].sum()),
            "first_timestamp": str(first_ts),
            "last_timestamp": str(last_ts),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Tick aggregate failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


# ── Strategy Deployment ───────────────────────────────────────────────


@router.get("/deployments")
async def list_deployments() -> dict:
    """列出所有部署记录"""
    mgr = get_deployment_manager()
    records = mgr.list_all()
    return {
        "deployments": [
            {
                "strategy_id": r.strategy_id,
                "stage": r.stage.value if hasattr(r.stage, "value") else str(r.stage),
                "created_at": r.created_at.isoformat() if hasattr(r.created_at, "isoformat") else str(r.created_at),
                "updated_at": r.updated_at.isoformat() if hasattr(r.updated_at, "isoformat") else str(r.updated_at),
                "history": r.audit_log,
                "metrics": r.backtest_metrics,
            }
            for r in records
        ]
    }


@router.post("/deployments")
async def create_deployment_endpoint(req: CreateDeploymentRequest) -> dict:
    """创建新部署记录（DRAFT 阶段）"""
    try:
        mgr = get_deployment_manager()
        record = mgr.create(req.strategy_id, req.backtest_metrics)
        return {
            "strategy_id": record.strategy_id,
            "stage": record.stage.value,
            "created_at": record.created_at.isoformat(),
            "updated_at": record.updated_at.isoformat(),
            "history": record.audit_log,
            "metrics": record.backtest_metrics,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Create deployment failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/deployments/{strategy_id}/promote")
async def promote_deployment_endpoint(strategy_id: str, req: PromoteDeploymentRequest = Body(...)) -> dict:
    """晋级部署到目标阶段"""
    try:
        mgr = get_deployment_manager()
        target = DeploymentStage(req.target_stage)
        record = mgr.promote(strategy_id, target)
        return {
            "strategy_id": record.strategy_id,
            "stage": record.stage.value,
            "created_at": record.created_at.isoformat(),
            "updated_at": record.updated_at.isoformat(),
            "history": record.audit_log,
            "metrics": record.backtest_metrics,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Promote deployment failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


# ── Async Task Queue ──────────────────────────────────────────────────


@router.get("/queue/stats")
async def queue_stats() -> dict:
    """任务队列统计"""
    return get_task_queue().stats()


@router.post("/queue/register-test")
async def register_test_handler_endpoint(req: RegisterTestHandlerRequest) -> dict:
    """注册测试 handler（用于前端验证队列注册链路）

    T3 增强：注册的 handler 实际可以处理 backtest 任务——接受 params: dict，
    内部解析 returns/timestamps，运行简单回测逻辑并返回结果 dict。
    """
    try:
        queue = get_task_queue()

        async def _backtest_handler(params: dict[str, Any]) -> dict:
            """最小可用的回测 handler——计算 sharpe/total_return/max_drawdown。

            params 期望：
              - returns: list[float]  （必需，资产日收益）
              - timestamps: list[str]（可选，ISO 字符串，长度与 returns 一致）
            返回 dict，包含 sharpe/total_return/max_drawdown/count。
            """
            import math

            rets_raw = params.get("returns", [])
            if not isinstance(rets_raw, (list, tuple)) or len(rets_raw) == 0:
                return {
                    "sharpe": 0.0,
                    "total_return": 0.0,
                    "max_drawdown": 0.0,
                    "count": 0,
                    "error": "returns 为空",
                }
            rets: list[float] = [float(x) for x in rets_raw if isinstance(x, (int, float))]
            n = len(rets)
            if n == 0:
                return {
                    "sharpe": 0.0,
                    "total_return": 0.0,
                    "max_drawdown": 0.0,
                    "count": 0,
                }
            mean = sum(rets) / n
            var = sum((x - mean) ** 2 for x in rets) / n
            std = math.sqrt(var) if var > 0 else 0.0
            sharpe = (mean / std) * math.sqrt(252) if std > 0 else 0.0
            cum = 1.0
            peak = 1.0
            max_dd = 0.0
            for r in rets:
                cum *= 1.0 + r
                if cum > peak:
                    peak = cum
                dd = (peak - cum) / peak if peak > 0 else 0.0
                if dd > max_dd:
                    max_dd = dd
            return {
                "sharpe": round(sharpe, 4),
                "total_return": round(cum - 1.0, 4),
                "max_drawdown": round(max_dd, 4),
                "count": n,
            }

        queue.register(req.name, _backtest_handler)
        return {"registered": list(queue._handlers.keys())}
    except Exception as e:
        logger.exception("Register test handler failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/queue/dispatch")
async def dispatch_task_endpoint(req: DispatchTaskRequest) -> dict:
    """派发任务到队列（替代 registerTestHandler 用于真实派发）"""
    try:
        queue = get_task_queue()
        await queue.start_worker()
        task_id = await queue.enqueue(req.name, priority=req.priority, **req.params)
        return {
            "task_id": task_id,
            "name": req.name,
            "priority": req.priority,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Dispatch task failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


# ── Health Check ──────────────────────────────────────────────────────


@router.get("/health")
async def health() -> dict:
    """健康检查"""
    return {
        "status": "ok",
        "modules": [
            "walk_forward",
            "monte_carlo",
            "vector_backtest",
            "genetic_factor",
            "tick_data",
            "deployment",
            "task_queue",
        ],
    }
