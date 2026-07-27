"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.analysis — IC 分析器
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.analysis.ic_analyzer import (
    calc_ic_series,
    calc_ic_summary,
)
from backend.src.apps.strategies.infrastructure.factor_engine.analysis.ic_autocorr import (
    _simple_acf,
    calc_ic_autocorrelation,
)
from backend.src.apps.strategies.infrastructure.factor_engine.analysis.ic_decay import calc_ic_decay, calc_pct_lag


@pytest.fixture
def sample_df():
    np.random.seed(42)
    n = 50
    dates = ["2024-01-01"] * 25 + ["2024-01-02"] * 25
    symbols = ["A"] * 5 + ["B"] * 5 + ["C"] * 5 + ["D"] * 5 + ["E"] * 5
    symbols = symbols * 2
    return pd.DataFrame(
        {
            "date": dates,
            "symbol": symbols,
            "factor_score": np.random.randn(n),
            "1day_return": np.random.randn(50) * 0.02,
        }
    )


class TestCalcICSeries:
    def test_basic_ic_calculation(self, sample_df):
        result = calc_ic_series(sample_df, "factor_score", "1day_return")
        assert not result.empty
        assert "ic" in result.columns
        assert "rank_ic" in result.columns
        assert "ir" in result.columns
        assert "n_stocks" in result.columns

    def test_returns_empty_on_missing_date(self):
        df = pd.DataFrame(
            {
                "symbol": ["A", "B"],
                "factor_score": [1.0, 2.0],
                "1day_return": [0.01, 0.02],
            }
        )
        result = calc_ic_series(df, "factor_score", "1day_return")
        assert result.empty


class TestCalcICSummary:
    def test_basic_summary(self, sample_df):
        ic_df = calc_ic_series(sample_df, "factor_score", "1day_return")
        summary = calc_ic_summary(ic_df, "factor_score")
        assert "IC_mean" in summary
        assert "Rank_IC" in summary
        assert "IC_std" in summary
        assert "IC_IR" in summary
        assert "IR" in summary

    def test_empty_ic_df(self):
        result = calc_ic_summary(pd.DataFrame(), "test")
        assert result == {}

    def test_p_value_included(self, sample_df):
        ic_df = calc_ic_series(sample_df, "factor_score", "1day_return")
        summary = calc_ic_summary(ic_df, "factor_score")
        assert "t_stat" in summary

    def test_monotonicity_is_none(self, sample_df):
        ic_df = calc_ic_series(sample_df, "factor_score", "1day_return")
        summary = calc_ic_summary(ic_df, "factor_score")
        assert summary["monotonicity"] is None

    def test_positive_negative_ic_probs(self, sample_df):
        ic_df = calc_ic_series(sample_df, "factor_score", "1day_return")
        summary = calc_ic_summary(ic_df, "factor_score")
        assert "P(IC>0.02)" in summary
        assert "P(IC<-0.02)" in summary
        assert 0 <= summary["P(IC>0.02)"] <= 1


class TestCalcPctLag:
    def test_basic_lag_calculation(self, sample_df):
        result = calc_pct_lag(sample_df, "1day_return", "symbol", max_lag=3)
        assert "returns_lag1" in result.columns
        assert "returns_lag2" in result.columns
        assert "returns_lag3" in result.columns

    def test_lag_values_differ(self, sample_df):
        result = calc_pct_lag(sample_df, "1day_return", "symbol", max_lag=2)
        assert not result["returns_lag1"].equals(result["returns_lag2"])


class TestCalcICDecay:
    def test_basic_decay(self, sample_df):
        df_with_lags = calc_pct_lag(sample_df, "1day_return", "symbol", max_lag=3)
        result = calc_ic_decay(df_with_lags, "factor_score", max_lag=3)
        assert not result.empty
        assert "lag" in result.columns
        assert "ic_mean" in result.columns
        assert "rank_ic_mean" in result.columns

    def test_missing_lag_columns_skipped(self, sample_df):
        result = calc_ic_decay(sample_df, "factor_score", max_lag=5)
        assert result.empty


class TestCalcICAutocorrelation:
    def test_with_statsmodels_or_fallback(self):
        ic_series = pd.Series(range(50))
        result = calc_ic_autocorrelation(ic_series, nlags=5)
        assert "acf" in result
        assert "confint" in result
        assert len(result["acf"]) > 0

    def test_small_series_reduces_nlags(self):
        ic_series = pd.Series([1, 2, 3, 4, 5])
        result = calc_ic_autocorrelation(ic_series, nlags=20)
        assert len(result["acf"]) <= 4


class TestSimpleACF:
    def test_first_value_is_one(self):
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        result = _simple_acf(x, 3)
        assert result[0] == 1.0

    def test_zero_variance(self):
        x = np.array([5.0, 5.0, 5.0, 5.0])
        result = _simple_acf(x, 3)
        assert result[0] == 1.0
        assert all(v == 0.0 for v in result[1:])

    def test_expected_length(self):
        x = np.random.randn(100)
        result = _simple_acf(x, 5)
        assert len(result) == 6
