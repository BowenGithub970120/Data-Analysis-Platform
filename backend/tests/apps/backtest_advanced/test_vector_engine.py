"""
pytest 测试: backend/backtrader_engine/advanced/vector_engine.py
"""

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.backtrader_engine.advanced.vector_engine import (
    VectorBTResult,
    grid_search_vector_bt,
    vector_backtest,
)


def _make_price_series(n: int = 252, seed: int = 42) -> pd.Series:
    np.random.seed(seed)
    return pd.Series(100 + np.cumsum(np.random.randn(n) * 0.5))


def _simple_signals(prices: pd.Series, window: int = 20) -> pd.Series:
    """简单的均线信号：价格在均线上方则持仓"""
    return pd.Series(np.where(prices > prices.rolling(window).mean(), 1, 0))


class TestVectorBacktest:
    def test_basic_long_only(self):
        prices = _make_price_series(252)
        signals = _simple_signals(prices)
        result = vector_backtest(prices, signals, initial_capital=1.0)
        assert isinstance(result, VectorBTResult)
        assert len(result.equity_curve) == 252
        assert result.metrics["n_trades"] >= 0

    def test_metrics_keys(self):
        prices = _make_price_series(100)
        signals = _simple_signals(prices)
        result = vector_backtest(prices, signals)
        for key in ["total_return", "annualized_return", "sharpe", "max_drawdown", "n_trades"]:
            assert key in result.metrics

    def test_short_not_allowed(self):
        prices = _make_price_series(100)
        signals = pd.Series([-1, 0, 1, -1, 0] * 20)
        result = vector_backtest(prices, signals, allow_short=False)
        # 任何 -1 都被强制改成 0
        # 验证 positions 中没有 -1
        assert (result.positions >= 0).all()

    def test_short_allowed(self):
        prices = _make_price_series(100)
        signals = pd.Series([-1, 0, 1, -1, 0] * 20)
        result = vector_backtest(prices, signals, allow_short=True)
        # 允许做空时，-1 保留
        assert (result.positions == -1).any()

    def test_commission_reduces_return(self):
        prices = _make_price_series(252)
        signals = _simple_signals(prices)
        no_cost = vector_backtest(prices, signals, commission_rate=0, slippage_rate=0)
        with_cost = vector_backtest(prices, signals, commission_rate=0.01, slippage_rate=0.01)
        # 有交易成本的总收益应该更低
        assert with_cost.metrics["total_return"] <= no_cost.metrics["total_return"]

    def test_mismatched_length_raises(self):
        prices = _make_price_series(100)
        signals = pd.Series([1] * 50)
        with pytest.raises(ValueError, match="长度不一致"):
            vector_backtest(prices, signals)

    def test_works_with_ndarray(self):
        prices = np.array([100.0] * 100)
        signals = np.array([1] * 100)
        result = vector_backtest(prices, signals, initial_capital=1.0)
        # 价格不变 + 一直持仓 = 收益为 0
        assert result.metrics["total_return"] == 0.0

    def test_trades_recorded(self):
        prices = _make_price_series(252)
        signals = _simple_signals(prices)
        result = vector_backtest(prices, signals)
        # 至少有一次调仓
        if result.metrics["n_trades"] > 0:
            assert "timestamp" in result.trades.columns
            assert "price" in result.trades.columns
            assert "position_after" in result.trades.columns


class TestGridSearchVectorBT:
    def test_grid_search_basic(self):
        prices = _make_price_series(252)
        signal_funcs = {"ma_cross": _simple_signals}
        param_grids = {"ma_cross": {"window": [5, 10, 20]}}
        results = grid_search_vector_bt(prices, signal_funcs, param_grids, initial_capital=1.0, top_n=3)
        assert len(results) == 3
        # 按 sharpe 降序
        for i in range(len(results) - 1):
            assert results[i]["sharpe"] >= results[i + 1]["sharpe"]

    def test_grid_search_top_n(self):
        prices = _make_price_series(252)
        signal_funcs = {"ma_cross": _simple_signals}
        param_grids = {"ma_cross": {"window": [5, 10, 20, 30, 60]}}
        results = grid_search_vector_bt(prices, signal_funcs, param_grids, top_n=2)
        assert len(results) == 2

    def test_grid_search_handles_failure(self):
        prices = _make_price_series(100)

        # 一个信号函数永远会失败
        def bad_signal(prices, **kwargs):
            raise RuntimeError("always fail")

        signal_funcs = {"bad": bad_signal, "good": _simple_signals}
        param_grids = {"bad": {"w": [1]}, "good": {"window": [20]}}
        results = grid_search_vector_bt(prices, signal_funcs, param_grids, top_n=5)
        # 至少 good 应该有结果
        assert any(r["signal"] == "good" for r in results)
