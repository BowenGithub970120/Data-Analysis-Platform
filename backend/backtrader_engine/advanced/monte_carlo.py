"""
Monte Carlo Simulation
======================
对回测收益序列做重采样，估算策略表现的概率分布：
- 最大回撤分布
- 终值分布
- 夏普比率分布
- 失败概率（最大回撤超过阈值的概率）

对标：QuantConnect / pyfolio
MVP 范围：自助法重采样（bootstrap）+ 单变量扰动
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class MonteCarloResult:
    """Monte Carlo 模拟结果"""
    n_simulations: int
    final_values: np.ndarray
    max_drawdowns: np.ndarray
    sharpe_ratios: np.ndarray
    var_95: float
    cvar_95: float
    probability_of_loss: float
    confidence_intervals: dict[str, dict[str, float]] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {
            'n_simulations': self.n_simulations,
            'var_95': self.var_95,
            'cvar_95': self.cvar_95,
            'probability_of_loss': self.probability_of_loss,
            'confidence_intervals': self.confidence_intervals,
            'final_value_stats': {
                'mean': float(np.mean(self.final_values)),
                'median': float(np.median(self.final_values)),
                'std': float(np.std(self.final_values)),
                'min': float(np.min(self.final_values)),
                'max': float(np.max(self.final_values))
            },
            'max_drawdown_stats': {
                'mean': float(np.mean(self.max_drawdowns)),
                'median': float(np.median(self.max_drawdowns)),
                'worst': float(np.min(self.max_drawdowns))
            }
        }


def bootstrap_returns(
    returns: np.ndarray,
    n_simulations: int = 1000,
    seed: int | None = None
) -> np.ndarray:
    """
    自助法重采样：每次从原 returns 数组中有放回地抽取 n 个样本

    Args:
        returns: 原始收益序列（已去 NaN）
        n_simulations: 模拟次数
        seed: 随机种子（保证可复现）

    Returns:
        shape=(n_simulations, len(returns)) 的二维数组
    """
    if seed is not None:
        np.random.seed(seed)

    n = len(returns)
    if n == 0:
        raise ValueError('收益序列为空')

    # 转 numpy 数组以支持多维索引（pd.Series 不支持）
    if hasattr(returns, 'values'):
        returns = np.asarray(returns, dtype=float)
    indices = np.random.randint(0, n, size=(n_simulations, n))
    return returns[indices].astype(float)


def compute_max_drawdown(equity: np.ndarray) -> float:
    """从权益曲线计算最大回撤（负数）"""
    if len(equity) < 2:
        return 0.0
    running_max = np.maximum.accumulate(equity)
    drawdown = (equity - running_max) / running_max
    return float(np.min(drawdown))


def compute_sharpe(returns: np.ndarray, periods_per_year: int = 252) -> float:
    """夏普比率（假设年化 252 期）"""
    if len(returns) < 2 or np.std(returns) == 0:
        return 0.0
    return float(np.mean(returns) / np.std(returns) * math.sqrt(periods_per_year))


def run_monte_carlo(
    returns: pd.Series | np.ndarray,
    n_simulations: int = 1000,
    initial_capital: float = 1.0,
    confidence_levels: list[float] | None = None,
    seed: int | None = 42
) -> MonteCarloResult:
    """
    主入口：运行 Monte Carlo 模拟

    Args:
        returns: 原始回测收益序列
        n_simulations: 模拟次数（建议 1000-10000）
        initial_capital: 初始资金
        confidence_levels: 置信水平列表，默认 [0.05, 0.25, 0.5, 0.75, 0.95]
        seed: 随机种子

    Returns:
        MonteCarloResult
    """
    if confidence_levels is None:
        confidence_levels = [0.05, 0.25, 0.5, 0.75, 0.95]

    # 转为 numpy + 清洗
    if isinstance(returns, pd.Series):
        arr = returns.dropna().values
    else:
        arr = np.asarray(returns, dtype=float)
        arr = arr[~np.isnan(arr)]

    if len(arr) < 10:
        raise ValueError(f'收益序列太短（{len(arr)} 行），至少需要 10 个样本')

    logger.info('开始 Monte Carlo 模拟：%d 次，原始序列 %d 个收益点',
                n_simulations, len(arr))

    sim_returns = bootstrap_returns(arr, n_simulations=n_simulations, seed=seed)

    # 模拟权益曲线 + 终值 + 回撤
    final_values = np.zeros(n_simulations)
    max_drawdowns = np.zeros(n_simulations)
    sharpe_ratios = np.zeros(n_simulations)

    for i in range(n_simulations):
        equity = initial_capital * np.cumprod(1 + sim_returns[i])
        final_values[i] = equity[-1]
        max_drawdowns[i] = compute_max_drawdown(equity)
        sharpe_ratios[i] = compute_sharpe(sim_returns[i])

    # 风险指标
    losses = initial_capital - final_values
    var_95 = float(np.percentile(losses, 95))
    cvar_mask = losses >= var_95
    cvar_95 = float(np.mean(losses[cvar_mask])) if cvar_mask.sum() > 0 else var_95
    probability_of_loss = float(np.mean(final_values < initial_capital))

    # 置信区间
    cis: dict[str, dict[str, float]] = {}
    for level in confidence_levels:
        cis[f'final_value_p{int(level * 100)}'] = {
            'low': float(np.percentile(final_values, level * 100)),
            'high': float(np.percentile(final_values, 100 - level * 100))
        }
        cis[f'max_drawdown_p{int(level * 100)}'] = {
            'low': float(np.percentile(max_drawdowns, 100 - level * 100)),
            'high': float(np.percentile(max_drawdowns, level * 100))
        }

    result = MonteCarloResult(
        n_simulations=n_simulations,
        final_values=final_values,
        max_drawdowns=max_drawdowns,
        sharpe_ratios=sharpe_ratios,
        var_95=var_95,
        cvar_95=cvar_95,
        probability_of_loss=probability_of_loss,
        confidence_intervals=cis
    )

    logger.info('Monte Carlo 完成：VaR95=%.4f, CVaR95=%.4f, 亏损概率=%.2f%%',
                var_95, cvar_95, probability_of_loss * 100)
    return result
