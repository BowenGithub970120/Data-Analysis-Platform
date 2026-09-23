"""
pytest 测试: backend/backtrader_engine/advanced/monte_carlo.py
"""

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.backtrader_engine.advanced.monte_carlo import (
    MonteCarloResult,
    bootstrap_returns,
    compute_max_drawdown,
    compute_sharpe,
    run_monte_carlo,
)


def _make_returns(n: int = 252, seed: int = 42) -> pd.Series:
    np.random.seed(seed)
    return pd.Series(np.random.randn(n) * 0.01)


class TestBootstrapReturns:
    def test_shape(self):
        returns = _make_returns(252)
        sim = bootstrap_returns(returns, n_simulations=100, seed=42)
        assert sim.shape == (100, 252)

    def test_reproducible_with_seed(self):
        returns = _make_returns(100)
        s1 = bootstrap_returns(returns, n_simulations=10, seed=42)
        s2 = bootstrap_returns(returns, n_simulations=10, seed=42)
        np.testing.assert_array_equal(s1, s2)

    def test_works_with_ndarray(self):
        returns = np.random.randn(100) * 0.01
        sim = bootstrap_returns(returns, n_simulations=50, seed=42)
        assert sim.shape == (50, 100)


class TestComputeMaxDrawdown:
    def test_increasing_equity(self):
        equity = np.array([1.0, 1.1, 1.2, 1.3])
        assert compute_max_drawdown(equity) == 0.0

    def test_decreasing_equity(self):
        equity = np.array([1.0, 0.8, 0.6, 0.5])
        # max drawdown = (0.5 - 1.0) / 1.0 = -0.5
        assert compute_max_drawdown(equity) == -0.5

    def test_volatile_equity(self):
        equity = np.array([1.0, 1.2, 0.9, 1.1, 0.7, 0.8])
        # max drawdown: 从 1.2 跌到 0.7 = (0.7-1.2)/1.2 ≈ -0.417
        dd = compute_max_drawdown(equity)
        assert -0.5 < dd < -0.4


class TestComputeSharpe:
    def test_constant_returns_zero_sharpe(self):
        returns = np.array([0.01, 0.01, 0.01, 0.01])
        assert compute_sharpe(returns) == 0.0  # std = 0

    def test_positive_returns_positive_sharpe(self):
        np.random.seed(42)
        returns = np.random.randn(252) * 0.01 + 0.0005  # 正向漂移
        sharpe = compute_sharpe(returns)
        assert sharpe > 0


class TestRunMonteCarlo:
    def test_basic_run(self):
        returns = _make_returns(252)
        result = run_monte_carlo(returns, n_simulations=100, seed=42)
        assert isinstance(result, MonteCarloResult)
        assert result.n_simulations == 100
        assert len(result.final_values) == 100
        assert len(result.max_drawdowns) == 100

    def test_var_and_cvar(self):
        returns = _make_returns(252)
        result = run_monte_carlo(returns, n_simulations=500, seed=42)
        # VaR 应该 >= 0（loss 是 initial - final）
        assert result.var_95 >= 0
        # CVaR 应该是最坏 5% 损失的平均，应该 >= VaR
        assert result.cvar_95 >= result.var_95 - 0.01

    def test_confidence_intervals(self):
        returns = _make_returns(252)
        result = run_monte_carlo(returns, n_simulations=200, seed=42)
        assert "final_value_p5" in result.confidence_intervals
        assert "low" in result.confidence_intervals["final_value_p5"]
        assert "high" in result.confidence_intervals["final_value_p5"]

    def test_too_short_series_raises(self):
        with pytest.raises(ValueError, match="太短"):
            run_monte_carlo(pd.Series([0.01, 0.02, 0.03]), n_simulations=10)

    def test_empty_series_raises(self):
        with pytest.raises(ValueError, match="太短"):
            run_monte_carlo(pd.Series([], dtype=float), n_simulations=10)

    def test_summary_keys(self):
        returns = _make_returns(252)
        result = run_monte_carlo(returns, n_simulations=100, seed=42)
        summary = result.summary()
        assert "n_simulations" in summary
        assert "var_95" in summary
        assert "cvar_95" in summary
        assert "probability_of_loss" in summary
        assert "final_value_stats" in summary
