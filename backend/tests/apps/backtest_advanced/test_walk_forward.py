"""
pytest 测试: backend/backtrader_engine/advanced/walk_forward.py
"""

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.backtrader_engine.advanced.walk_forward import (
    WalkForwardResult,
    aggregate_oos_equity,
    compute_aggregated_metrics,
    run_walk_forward,
    split_walk_forward,
)


def _make_price_series(n: int = 300) -> pd.Series:
    """生成测试用价格序列"""
    np.random.seed(42)
    return pd.Series(100 + np.cumsum(np.random.randn(n) * 0.5))


class TestSplitWalkForward:
    def test_basic_split(self):
        df = _make_price_series(300)
        windows = split_walk_forward(df, train_size=100, test_size=50, step_size=50)
        assert len(windows) == 4  # (300 - 150) / 50 + 1
        for train_df, test_df, start, end in windows:
            assert len(train_df) == 100
            assert len(test_df) == 50
            assert end - start == 150

    def test_overlapping_windows(self):
        df = _make_price_series(200)
        windows = split_walk_forward(df, train_size=50, test_size=30, step_size=20)
        # 步长 < test_size 时会有重叠
        assert len(windows) >= 5

    def test_too_small_data_raises(self):
        df = _make_price_series(50)
        with pytest.raises(ValueError, match="不足"):
            split_walk_forward(df, train_size=100, test_size=50)

    def test_no_step_means_no_overlap(self):
        df = _make_price_series(200)
        windows = split_walk_forward(df, train_size=50, test_size=50, step_size=None)
        # 验证窗口不重叠：每个窗口的 test_end 等于下一个窗口的 train_start
        for i in range(len(windows) - 1):
            _current_end = windows[i][3]
            _next_start = windows[i + 1][2]
            # next_start 应该是 current_end - train_size + step = current_end (因为 step=50=test_size)
            # 但 cursor 是 window 的开始，next window 的 cursor 应该是 cursor + 50
            # 当前窗口的 test_end = cursor + train_size + test_size
            # 下一窗口的 start = (cursor + step)
            # 不重叠意味着 next_start + train_size = current_end - test_size + test_size = current_end
            assert windows[i + 1][2] == windows[i][2] + 50


class TestComputeAggregatedMetrics:
    def test_basic_metrics(self):
        equity = pd.Series(np.linspace(1.0, 1.5, 100))
        metrics = compute_aggregated_metrics(equity)
        assert "sharpe" in metrics
        assert "max_drawdown" in metrics
        assert "total_return" in metrics
        assert "annualized_return" in metrics
        assert 0.45 < metrics["total_return"] < 0.55

    def test_empty_equity(self):
        equity = pd.Series(dtype=float)
        metrics = compute_aggregated_metrics(equity)
        assert metrics["sharpe"] == 0.0
        assert metrics["max_drawdown"] == 0.0

    def test_drawdown_negative(self):
        equity = pd.Series([1.0, 1.2, 0.8, 0.6, 0.9])
        metrics = compute_aggregated_metrics(equity)
        assert metrics["max_drawdown"] < 0


class TestAggregateOOS:
    def test_aggregate_empty(self):
        result = aggregate_oos_equity([])
        assert result.empty

    def test_aggregate_single_segment(self):
        np.random.seed(42)
        returns = pd.Series(np.random.randn(50) * 0.01)
        equity = aggregate_oos_equity([returns])
        assert len(equity) == 50
        # 第一个值：initial_capital * (1 + first_return)
        expected_first = 1.0 * (1 + returns.iloc[0])
        assert abs(equity.iloc[0] - expected_first) < 1e-6

    def test_aggregate_dedup_overlapping(self):
        # 同一天在两个段里出现，应该用后一个
        idx = pd.date_range("2026-01-01", periods=10)
        s1 = pd.Series([0.01] * 10, index=idx)
        s2 = pd.Series([0.05] * 10, index=idx)
        equity = aggregate_oos_equity([s1, s2])
        # 因为去重后取后一个（s2），所以收益 = 0.05 持续 10 期
        # 应该是 initial_capital * (1.05)^10 ≈ 1.629
        expected = 1.0 * (1.05**10)
        assert abs(equity.iloc[-1] - expected) < 0.01


class TestRunWalkForward:
    def test_basic_run(self):
        df = _make_price_series(500)

        # 简单优化函数：选择滚动 20 日均线
        def optimize(train):
            return {"window": 20}

        def backtest(test, params):
            returns = test.pct_change().fillna(0)
            return returns

        result = run_walk_forward(df, optimize, backtest, train_size=200, test_size=100, step_size=100)
        assert isinstance(result, WalkForwardResult)
        assert len(result.windows) >= 2
        assert result.aggregated_metrics is not None
        assert "sharpe" in result.aggregated_metrics

    def test_optimize_failure_uses_default(self):
        df = _make_price_series(300)

        def bad_optimize(train):
            raise RuntimeError("optimize failed")

        def backtest(test, params):
            return test.pct_change().fillna(0)

        result = run_walk_forward(df, bad_optimize, backtest, train_size=100, test_size=50)
        # 优化失败的窗口应该被记录但用默认参数
        assert len(result.windows) >= 1
        for w in result.windows:
            assert w.best_params == {}

    def test_no_valid_windows(self):
        df = _make_price_series(100)
        with pytest.raises(ValueError):
            run_walk_forward(df, lambda x: {}, lambda x, p: pd.Series(), train_size=80, test_size=50)
