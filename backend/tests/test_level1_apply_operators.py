"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.operators.level1_apply — Level 1 应用算子
"""

from __future__ import annotations

import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.operators.level1_apply import (
    ADV,
    CAP,
    CORRELATION,
    COUNT,
    COVARIANCE,
    CROSS,
    DECAY_LINEAR,
    DELTA,
    EVERY,
    EXIST,
    FILTER,
    FUTURE_RETURNS,
    IF,
    MAX,
    MIN,
    PRODUCT,
    RANK,
    RETURNS,
    STDDEV,
    SUMIF,
    TS_ARGMAX,
    TS_ARGMIN,
    TS_MAX,
    TS_MEAN,
    TS_MIN,
    TS_RANK,
    VALUEWHEN,
    VWAP,
)


@pytest.fixture
def multiindex_series():
    dates = ["2024-01-01"] * 3 + ["2024-01-02"] * 3 + ["2024-01-03"] * 3
    symbols = ["A", "B", "C"] * 3
    values = [1.0, 2.0, 3.0, 1.5, 2.5, 3.5, 2.0, 3.0, 4.0]
    idx = pd.MultiIndex.from_arrays([dates, symbols], names=["date", "symbol"])
    return pd.Series(values, index=idx)


@pytest.fixture
def multiindex_close():
    dates = ["2024-01-01"] * 3 + ["2024-01-02"] * 3 + ["2024-01-03"] * 3
    symbols = ["A", "B", "C"] * 3
    values = [10.0, 20.0, 30.0, 10.5, 21.0, 31.5, 11.0, 22.0, 32.0]
    idx = pd.MultiIndex.from_arrays([dates, symbols], names=["date", "symbol"])
    return pd.Series(values, index=idx)


class TestIFOperator:
    def test_basic_if(self):
        cond = pd.Series([True, False, True])
        true_vals = pd.Series([1, 2, 3])
        false_vals = pd.Series([0, 0, 0])
        result = IF(cond, true_vals, false_vals)
        assert result.iloc[0] == 1
        assert result.iloc[1] == 0
        assert result.iloc[2] == 3


class TestRankOperator:
    def test_rank_cross_section(self, multiindex_series):
        result = RANK(multiindex_series)
        assert -0.5 <= result.min() <= result.max() <= 0.5

    def test_rank_all_same_values(self):
        dates = ["2024-01-01", "2024-01-01", "2024-01-01"]
        symbols = ["A", "B", "C"]
        idx = pd.MultiIndex.from_arrays([dates, symbols], names=["date", "symbol"])
        s = pd.Series([5.0, 5.0, 5.0], index=idx)
        result = RANK(s)
        assert result.min() == result.max()


class TestReturnsOperator:
    def test_returns_basic(self, multiindex_close):
        result = RETURNS(multiindex_close)
        assert result is not None


class TestFutureReturnsOperator:
    def test_future_returns_basic(self, multiindex_close):
        result = FUTURE_RETURNS(multiindex_close)
        assert result is not None


class TestSTDDEVOperator:
    def test_stddev_with_enough_data(self):
        dates = ["2024-01-01"] * 3 + ["2024-01-02"] * 3 + ["2024-01-03"] * 3
        symbols = ["A", "A", "A", "A", "A", "A", "A", "A", "A"]
        values = list(range(1, 10))
        idx = pd.MultiIndex.from_arrays([dates, symbols], names=["date", "symbol"])
        s = pd.Series(values, index=idx)
        result = STDDEV(s, window=2)
        assert result is not None


class TestCorrelationOperator:
    def test_correlation(self, multiindex_series):
        s2 = multiindex_series * 2
        result = CORRELATION(multiindex_series, s2, 3)
        assert result is not None


class TestMinMaxOperators:
    def test_min_basic(self, multiindex_series):
        result = MIN(multiindex_series, 2.0)
        assert result is not None

    def test_max_basic(self, multiindex_series):
        result = MAX(multiindex_series, 2.0)
        assert result is not None


class TestTSRankOperator:
    def test_ts_rank(self, multiindex_series):
        result = TS_RANK(multiindex_series, 2)
        assert result is not None


class TestDeltaOperator:
    def test_delta(self, multiindex_series):
        result = DELTA(multiindex_series, 1)
        assert result is not None


class TestTSMinMaxOperators:
    def test_ts_min(self, multiindex_series):
        result = TS_MIN(multiindex_series, 2)
        assert result is not None

    def test_ts_max(self, multiindex_series):
        result = TS_MAX(multiindex_series, 2)
        assert result is not None

    def test_ts_argmax(self, multiindex_series):
        result = TS_ARGMAX(multiindex_series, 2)
        assert result is not None

    def test_ts_argmin(self, multiindex_series):
        result = TS_ARGMIN(multiindex_series, 2)
        assert result is not None


class TestTSMeanOperator:
    def test_ts_mean(self, multiindex_series):
        result = TS_MEAN(multiindex_series, 2)
        assert result is not None


class TestDecayLinearOperator:
    def test_decay_linear(self, multiindex_series):
        result = DECAY_LINEAR(multiindex_series, 2)
        assert result is not None


class TestProductOperator:
    def test_product(self, multiindex_series):
        result = PRODUCT(multiindex_series, 2)
        assert result is not None


class TestCovarianceOperator:
    def test_covariance(self, multiindex_series):
        s2 = multiindex_series + 1
        result = COVARIANCE(multiindex_series, s2, 3)
        assert result is not None


class TestVWAPOperator:
    def test_vwap(self, multiindex_close):
        volume = pd.Series(100, index=multiindex_close.index)
        result = VWAP(multiindex_close, volume)
        assert result is not None


class TestCAPOperator:
    def test_cap(self, multiindex_close):
        shares = pd.Series([100, 200, 300, 100, 200, 300, 100, 200, 300], index=multiindex_close.index)
        result = CAP(multiindex_close, shares)
        assert result is not None
        assert result.iloc[0] == 1000.0


class TestCountEveryExistOperators:
    def test_count(self, multiindex_series):
        cond = multiindex_series > 2
        result = COUNT(cond, 2)
        assert result is not None

    def test_every(self, multiindex_series):
        cond = multiindex_series > 0
        result = EVERY(cond, 2)
        assert result is not None

    def test_exist(self, multiindex_series):
        cond = multiindex_series > 2
        result = EXIST(cond, 2)
        assert result is not None


class TestFilterOperator:
    def test_filter_basic(self):
        s = pd.Series([True, False, True, False, False])
        result = FILTER(s, 2)
        assert result.iloc[0] == True
        assert result.iloc[1] == False


class TestSUMIFOperator:
    def test_sumif(self, multiindex_series):
        cond = multiindex_series > 2
        result = SUMIF(multiindex_series, cond, 2)
        assert result is not None


class TestCrossOperators:
    def test_cross_up_multiindex(self, multiindex_series):
        s1 = multiindex_series
        s2 = multiindex_series * 0.8
        result = CROSS(s1, s2)
        assert result is not None

    def test_cross_up_basic(self):
        s1 = pd.Series([1.0, 2.0, 3.0, 3.0, 3.0])
        s2 = pd.Series([2.0, 2.0, 2.0, 2.0, 2.0])
        result = CROSS(s1, s2)
        assert result.iloc[2] == True


class TestValueWhenOperator:
    def test_valuewhen(self, multiindex_series):
        cond = multiindex_series > 2
        result = VALUEWHEN(cond, multiindex_series)
        assert result is not None


class TestADVOperator:
    def test_adv(self, multiindex_close):
        result = ADV(multiindex_close, 2)
        assert result is not None
