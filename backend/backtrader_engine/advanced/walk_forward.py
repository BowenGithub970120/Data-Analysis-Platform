"""
Walk-Forward Analysis
=====================
滚动窗口验证：将数据集切成多个 (in-sample, out-of-sample) 窗口，
先在 in-sample 段优化/拟合，再在 out-of-sample 段验证。
最终拼接所有 OOS 段得到 OOS 收益曲线。

对标：QuantConnect Lean / Zipline
MVP 范围：等宽窗口 + 固定步长（不支持锚定窗口 anchored）
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class WalkForwardWindow:
    """单个窗口的结果"""
    window_id: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    best_params: dict[str, Any]
    oos_metrics: dict[str, float] = field(default_factory=dict)
    oos_equity: pd.Series | None = None


@dataclass
class WalkForwardResult:
    """Walk-Forward 整体结果"""
    windows: list[WalkForwardWindow] = field(default_factory=list)
    oos_equity_curve: pd.Series | None = None
    aggregated_metrics: dict[str, float] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {
            'n_windows': len(self.windows),
            'aggregated_metrics': self.aggregated_metrics,
            'windows': [
                {
                    'window_id': w.window_id,
                    'train_period': f'{w.train_start} → {w.train_end}',
                    'test_period': f'{w.test_start} → {w.test_end}',
                    'best_params': w.best_params,
                    'oos_metrics': w.oos_metrics
                }
                for w in self.windows
            ]
        }


def split_walk_forward(
    df: pd.DataFrame,
    train_size: int,
    test_size: int,
    step_size: int | None = None
) -> list[tuple[pd.DataFrame, pd.DataFrame, int, int]]:
    """
    切分 Walk-Forward 窗口

    Args:
        df: 完整数据（按时间升序）
        train_size: 训练窗口大小（行数）
        test_size: 测试窗口大小（行数）
        step_size: 滚动步长（默认 = test_size，即不重叠）

    Returns:
        [(train_df, test_df, train_start_idx, test_end_idx), ...]
    """
    if step_size is None:
        step_size = test_size

    if len(df) < train_size + test_size:
        raise ValueError(
            f'数据长度 {len(df)} 不足，需要至少 {train_size + test_size} 行'
        )

    windows: list[tuple[pd.DataFrame, pd.DataFrame, int, int]] = []
    cursor = 0
    window_id = 0

    while cursor + train_size + test_size <= len(df):
        train_end = cursor + train_size
        test_end = train_end + test_size

        train_df = df.iloc[cursor:train_end]
        test_df = df.iloc[train_end:test_end]

        windows.append((train_df, test_df, cursor, test_end))
        window_id += 1
        cursor += step_size

    logger.info('Walk-Forward 切分完成：%d 个窗口（train=%d, test=%d, step=%d）',
                len(windows), train_size, test_size, step_size)
    return windows


def aggregate_oos_equity(
    oos_segments: list[pd.Series],
    initial_capital: float = 1.0
) -> pd.Series:
    """
    拼接所有 OOS 段的收益曲线。

    T5 严格拼接规则：调用方必须只把每个窗口的 test_df 段（oos_returns）
    传入本函数，不允许混入 train_df 段。
    本函数内部：直接 concat 各段 → 去重 index（保留最后一条）→ 排序 →
    折算成累计净值。返回的 equity 曲线长度 = sum(len(test_segment_i))。
    """
    if not oos_segments:
        return pd.Series(dtype=float)

    combined = pd.concat(oos_segments)
    combined = combined[~combined.index.duplicated(keep='last')]
    combined = combined.sort_index()
    equity = initial_capital * (1 + combined).cumprod()
    return equity


def compute_aggregated_metrics(equity: pd.Series) -> dict[str, float]:
    """从权益曲线计算汇总指标（夏普、最大回撤、年化收益）"""
    if equity.empty or len(equity) < 2:
        return {'sharpe': 0.0, 'max_drawdown': 0.0, 'total_return': 0.0, 'annualized_return': 0.0}

    returns = equity.pct_change().dropna()
    if returns.std() == 0 or returns.empty:
        return {'sharpe': 0.0, 'max_drawdown': 0.0, 'total_return': 0.0, 'annualized_return': 0.0}

    # 假设日频数据
    sharpe = float(returns.mean() / returns.std() * (252 ** 0.5))

    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max
    max_dd = float(drawdown.min())

    total_return = float((equity.iloc[-1] / equity.iloc[0]) - 1)
    n_years = len(equity) / 252
    annualized = float((equity.iloc[-1] / equity.iloc[0]) ** (1 / n_years) - 1) if n_years > 0 else 0.0

    return {
        'sharpe': round(sharpe, 4),
        'max_drawdown': round(max_dd, 4),
        'total_return': round(total_return, 4),
        'annualized_return': round(annualized, 4)
    }


def run_walk_forward(
    df: pd.DataFrame,
    optimize_fn: Callable[[pd.DataFrame], dict[str, Any]],
    backtest_fn: Callable[[pd.DataFrame, dict[str, Any]], pd.Series],
    train_size: int,
    test_size: int,
    step_size: int | None = None,
    initial_capital: float = 1.0
) -> WalkForwardResult:
    """
    主入口：执行 Walk-Forward

    Args:
        df: 完整 OHLCV 数据
        optimize_fn: 在训练集上调优参数，返回最优参数字典
        backtest_fn: 用给定参数回测，返回 returns Series（index = 时间）
        train_size: 训练窗口
        test_size: 测试窗口
        step_size: 滚动步长
        initial_capital: 初始资金（用于权益曲线归一化）

    Returns:
        WalkForwardResult
    """
    windows_data = split_walk_forward(df, train_size, test_size, step_size)
    result = WalkForwardResult()

    oos_segments: list[pd.Series] = []

    for window_id, (train_df, test_df, start_idx, end_idx) in enumerate(windows_data):
        # train_df：训练段，只参与 optimize_fn（参数寻优）
        # test_df：测试段，只参与 backtest_fn（OOS 验证）
        # 严格 OOS 拼接：oos_segments 仅追加 test_df 的回测结果
        try:
            best_params = optimize_fn(train_df)
        except Exception as e:
            logger.warning('窗口 %d 优化失败: %s，使用默认参数', window_id, e)
            best_params = {}

        try:
            oos_returns = backtest_fn(test_df, best_params)
        except Exception as e:
            logger.warning('窗口 %d 回测失败: %s', window_id, e)
            continue

        train_start = str(train_df.index[0]) if hasattr(train_df.index[0], 'strftime') else str(train_df.index[0])
        train_end = str(train_df.index[-1]) if hasattr(train_df.index[-1], 'strftime') else str(train_df.index[-1])
        test_start = str(test_df.index[0]) if hasattr(test_df.index[0], 'strftime') else str(test_df.index[0])
        test_end = str(test_df.index[-1]) if hasattr(test_df.index[-1], 'strftime') else str(test_df.index[-1])

        # T5: per-window oos_metrics——只对该窗口的 test 段（单段）计算 Sharpe，
        # 不是把所有 OOS 段累计起来再算 cumulative Sharpe。
        # 这里把 oos_returns 包成单元素 list 给 aggregate_oos_equity，
        # 等价于"只用一个 test 段构建 equity"——保留下来的语义就是 per-window。
        oos_metrics = compute_aggregated_metrics(
            aggregate_oos_equity([oos_returns], initial_capital=initial_capital)
        )

        window = WalkForwardWindow(
            window_id=window_id,
            train_start=train_start,
            train_end=train_end,
            test_start=test_start,
            test_end=test_end,
            best_params=best_params,
            oos_metrics=oos_metrics
        )
        result.windows.append(window)
        # 关键：只追加 test 段，绝不追加 train 段
        oos_segments.append(oos_returns)

    result.oos_equity_curve = aggregate_oos_equity(oos_segments, initial_capital)
    result.aggregated_metrics = compute_aggregated_metrics(result.oos_equity_curve)

    logger.info('Walk-Forward 完成：%d 个有效窗口，OOS Sharpe=%.4f',
                len(result.windows), result.aggregated_metrics.get('sharpe', 0))
    return result
