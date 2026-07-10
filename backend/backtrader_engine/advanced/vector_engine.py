"""
Vectorized Backtest Engine
==========================
轻量级向量化回测引擎，用 NumPy 实现核心场景：
- 多空信号同时存在
- 仓位管理（目标持仓比例）
- 交易成本（佣金 + 滑点）
- 单标的回测（不支持组合，未来扩展）

对标：vectorbt（但 API 简化 10 倍）
MVP 范围：单标的 + 简单仓位管理 + 完整交易成本
不包含：期权/期货/做空保证金/分红再投资
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class VectorBTResult:
    """向量化回测结果"""

    equity_curve: pd.Series
    positions: pd.Series
    returns: pd.Series
    trades: pd.DataFrame
    metrics: dict[str, float] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {
            "metrics": self.metrics,
            "n_trades": len(self.trades),
            "equity_curve": self.equity_curve.tolist(),
            "positions": self.positions.tolist(),
        }


def vector_backtest(
    prices: pd.Series | np.ndarray,
    signals: pd.Series | np.ndarray,
    initial_capital: float = 1.0,
    commission_rate: float = 0.0003,
    slippage_rate: float = 0.001,
    allow_short: bool = False,
    position_size: float = 1.0,
) -> VectorBTResult:
    """
    核心向量化回测函数

    Args:
        prices: 价格序列（建议 close）
        signals: 信号序列（1=多头, 0=空仓, -1=空头），与 prices 同长度
        initial_capital: 初始资金
        commission_rate: 佣金费率（双边）
        slippage_rate: 滑点费率（双边）
        allow_short: 是否允许做空
        position_size: 单次仓位大小（占总资金比例，0~1）

    Returns:
        VectorBTResult
    """
    if isinstance(prices, pd.Series):
        p = prices.values.astype(float)
        idx = prices.index
    else:
        p = np.asarray(prices, dtype=float)
        idx = pd.RangeIndex(len(p))

    if isinstance(signals, pd.Series):
        s = signals.values.astype(float)
    else:
        s = np.asarray(signals, dtype=float)

    if len(p) != len(s):
        raise ValueError(f"prices ({len(p)}) 与 signals ({len(s)}) 长度不一致")

    if not allow_short:
        s = np.where(s < 0, 0, s)  # 强制不允许做空（-1 改成 0，但 0/1 保留）

    # 计算目标仓位（每天：当前信号 × 单次仓位）
    target_positions = s * position_size

    # 仓位变化（只在调仓日有变化）
    position_diff = np.diff(target_positions, prepend=0.0)
    is_trade = position_diff != 0

    # 交易成本（每次调仓按仓位变化 × 价格 × (commission + slippage)）
    # 实际：从 initial_capital 扣除成本
    cost_per_trade = commission_rate + slippage_rate

    # 收益计算
    # 当日收益 = (今日收盘价 / 昨日收盘价 - 1) × 昨日持仓比例
    # 调仓日的收益按"前一日持仓"计算（保守处理，避免 lookahead）
    p_returns = np.zeros_like(p)
    p_returns[1:] = (p[1:] / p[:-1]) - 1

    # 应用仓位（用昨日信号）
    strat_returns = p_returns * np.concatenate([[0], target_positions[:-1]])

    # 调仓日的成本：在调仓日从收益中扣除
    cost_amount = is_trade.astype(float) * np.abs(position_diff) * cost_per_trade
    strat_returns = strat_returns - cost_amount

    # 权益曲线
    equity = initial_capital * np.cumprod(1 + strat_returns)

    equity_curve = pd.Series(equity, index=idx, name="equity")
    positions_series = pd.Series(target_positions, index=idx, name="position")
    returns_series = pd.Series(strat_returns, index=idx, name="return")

    # 交易记录
    trade_indices = np.where(is_trade)[0]
    trades = pd.DataFrame(
        {
            "timestamp": idx[trade_indices],
            "price": p[trade_indices],
            "position_before": np.concatenate([[0], target_positions[:-1]])[trade_indices],
            "position_after": target_positions[trade_indices],
            "cost": cost_amount[trade_indices] * initial_capital,
        }
    )

    # 性能指标
    metrics = _compute_metrics(equity, strat_returns, trades)

    return VectorBTResult(
        equity_curve=equity_curve, positions=positions_series, returns=returns_series, trades=trades, metrics=metrics
    )


def _compute_metrics(equity: np.ndarray, returns: np.ndarray, trades: pd.DataFrame) -> dict[str, float]:
    """计算回测性能指标"""
    if len(equity) < 2:
        return {
            "total_return": 0.0,
            "annualized_return": 0.0,
            "sharpe": 0.0,
            "max_drawdown": 0.0,
            "win_rate": 0.0,
            "n_trades": 0,
        }

    total_return = float(equity[-1] / equity[0] - 1)

    n_periods = len(equity)
    n_years = n_periods / 252
    annualized = float((equity[-1] / equity[0]) ** (1 / n_years) - 1) if n_years > 0 else 0.0

    # 夏普
    clean_returns = returns[~np.isnan(returns)]
    if len(clean_returns) > 1 and np.std(clean_returns) > 0:
        sharpe = float(np.mean(clean_returns) / np.std(clean_returns) * np.sqrt(252))
    else:
        sharpe = 0.0

    # 最大回撤
    running_max = np.maximum.accumulate(equity)
    drawdown = (equity - running_max) / running_max
    max_dd = float(np.min(drawdown))

    # 胜率（每笔交易的方向收益）
    win_rate = 0.0
    if len(trades) >= 2:
        # 按相邻两次同向调仓计算收益
        prev_pos = 0
        for _, row in trades.iterrows():
            if prev_pos != 0 and row["position_after"] == prev_pos:
                # 还在持仓中
                pass
            prev_pos = row["position_after"]
        # 简化：用 equity 计算胜率（每日收益 > 0 的天数）
        win_rate = float(np.mean(clean_returns > 0))

    return {
        "total_return": round(total_return, 4),
        "annualized_return": round(annualized, 4),
        "sharpe": round(sharpe, 4),
        "max_drawdown": round(max_dd, 4),
        "win_rate": round(win_rate, 4),
        "n_trades": int(len(trades)),
    }


def grid_search_vector_bt(
    prices: pd.Series,
    signal_funcs: dict[str, Callable[..., pd.Series]],
    param_grids: dict[str, dict[str, list[Any]]],
    initial_capital: float = 1.0,
    commission_rate: float = 0.0003,
    slippage_rate: float = 0.001,
    top_n: int = 5,
) -> list[dict[str, Any]]:
    """
    向量化参数搜索：批量跑多组参数组合，返回 top N 结果

    Args:
        prices: 价格序列
        signal_funcs: {'name': callable(prices, **params) -> signals}
        param_grids: {'name': {'param': [v1, v2, ...]}}
        top_n: 返回最优 N 个

    Returns:
        按 sharpe 降序的 top N 结果
    """
    results: list[dict[str, Any]] = []

    for signal_name, signal_fn in signal_funcs.items():
        grid = param_grids.get(signal_name, {})
        keys = list(grid.keys())
        values_product = list(__import__("itertools").product(*[grid[k] for k in keys]))

        for combo in values_product:
            params = dict(zip(keys, combo, strict=True))
            try:
                signals = signal_fn(prices, **params)
                bt = vector_backtest(
                    prices,
                    signals,
                    initial_capital=initial_capital,
                    commission_rate=commission_rate,
                    slippage_rate=slippage_rate,
                )
                results.append(
                    {
                        "signal": signal_name,
                        "params": params,
                        "sharpe": bt.metrics["sharpe"],
                        "total_return": bt.metrics["total_return"],
                        "max_drawdown": bt.metrics["max_drawdown"],
                        "n_trades": bt.metrics["n_trades"],
                    }
                )
            except Exception as e:
                logger.warning("参数组合 %s 失败: %s", params, e)
                continue

    results.sort(key=lambda x: x["sharpe"], reverse=True)
    return results[:top_n]
