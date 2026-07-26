"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.operators.level0_core — Level 0 核心算子
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.operators.level0_core import (
    ABS,
    AS_FLOAT,
    AVEDEV,
    CONST,
    DECAYLINEAR,
    DELAY,
    DIFF,
    DMA,
    EMA,
    FORCAST,
    HHV,
    HHVBARS,
    LAST,
    LLV,
    LLVBARS,
    LOG,
    MA,
    POWER,
    RD,
    REF,
    RET,
    SCALE,
    SIGN,
    SIGNEDPOWER,
    SLOPE,
    SMA,
    STD,
    SUM,
    WMA,
)


@pytest.fixture
def simple_series():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])


@pytest.fixture
def price_series():
    np.random.seed(42)
    return pd.Series(np.cumsum(np.random.randn(50) * 0.1 + 0.01) + 10)


class TestBasicOperators:
    def test_rd_rounds(self, simple_series):
        s = pd.Series([1.123, 2.456, 3.789])
        result = RD(s, 2)
        assert result.iloc[0] == 1.12
        assert result.iloc[1] == 2.46

    def test_ret_returns_last(self, simple_series):
        result = RET(simple_series, 1)
        assert result.iloc[0] == simple_series.iloc[-1]

    def test_ref_shifts(self, simple_series):
        result = REF(simple_series, 2)
        assert pd.isna(result.iloc[0])
        assert pd.isna(result.iloc[1])
        assert result.iloc[2] == simple_series.iloc[0]

    def test_diff_returns_difference(self, simple_series):
        result = DIFF(simple_series, 1)
        assert result.iloc[1] == 1.0  # 2 - 1

    def test_std_rolling(self, simple_series):
        result = STD(simple_series, 3)
        assert not pd.isna(result.iloc[2])

    def test_sum_rolling(self, simple_series):
        result = SUM(simple_series, 2)
        assert result.iloc[1] == 3.0  # 1 + 2

    def test_sum_cumulative(self, simple_series):
        result = SUM(simple_series, 0)
        assert result.iloc[-1] == simple_series.sum()

    def test_const_fills_with_last(self, simple_series):
        result = CONST(simple_series)
        assert (result == simple_series.iloc[-1]).all()


class TestRollingOperators:
    def test_hhv_max(self, simple_series):
        result = HHV(simple_series, 3)
        assert result.iloc[2] == 3.0

    def test_llv_min(self, simple_series):
        result = LLV(simple_series, 3)
        assert result.iloc[2] == 1.0

    def test_ma_moving_average(self, simple_series):
        result = MA(simple_series, 2)
        assert result.iloc[1] == 1.5

    def test_ema_weights(self, simple_series):
        result = EMA(simple_series, 3)
        assert not pd.isna(result.iloc[2])

    def test_sma_weights(self, simple_series):
        result = SMA(simple_series, 5, 1)
        assert not pd.isna(result.iloc[4])

    def test_dma_weights(self, simple_series):
        result = DMA(simple_series, 0.3)
        assert not pd.isna(result.iloc[0])

    def test_wma_weights(self, simple_series):
        result = WMA(simple_series, 3)
        assert not pd.isna(result.iloc[2])

    def test_avedev(self, simple_series):
        result = AVEDEV(simple_series, 3)
        assert not pd.isna(result.iloc[2])

    def test_slope_returns_slope(self, simple_series):
        result = SLOPE(simple_series, 3)
        assert not pd.isna(result.iloc[2])

    def test_forcast_prediction(self, simple_series):
        result = FORCAST(simple_series, 3)
        assert not pd.isna(result.iloc[2])

    def test_decaylinear(self, simple_series):
        result = DECAYLINEAR(simple_series, 3)
        assert not pd.isna(result.iloc[2])

    def test_hhvbars(self, simple_series):
        result = HHVBARS(simple_series, 5)
        assert not pd.isna(result.iloc[4])

    def test_llvbars(self, simple_series):
        result = LLVBARS(simple_series, 5)
        assert not pd.isna(result.iloc[4])


class TestMathOperators:
    def test_sign_positive(self):
        s = pd.Series([-2.0, -1.0, 0.0, 1.0, 2.0])
        result = SIGN(s)
        assert result.iloc[0] == -1.0
        assert result.iloc[3] == 1.0

    def test_signedpower(self):
        s = pd.Series([-2.0, -1.0, 0.0, 1.0, 2.0])
        result = SIGNEDPOWER(s, 2)
        assert result.iloc[0] == -4.0  # sign(-2) * 4 = -4
        assert result.iloc[4] == 4.0

    def test_abs(self):
        s = pd.Series([-3.0, -1.0, 0.0, 2.0, 4.0])
        result = ABS(s)
        assert result.iloc[0] == 3.0
        assert result.iloc[4] == 4.0

    def test_log(self):
        s = pd.Series([1.0, np.e, np.e**2])
        result = LOG(s)
        assert result.iloc[0] == 0.0
        assert result.iloc[1] == pytest.approx(1.0)

    def test_power(self):
        s = pd.Series([1.0, 2.0, 3.0])
        result = POWER(s, 2)
        assert result.iloc[0] == 1.0
        assert result.iloc[1] == 4.0

    def test_as_float(self):
        s = pd.Series([True, False, True])
        result = AS_FLOAT(s)
        assert result.iloc[0] == 1.0
        assert result.iloc[1] == 0.0


class TestLastOperator:
    def test_last_basic(self):
        s = pd.Series([0, 0, 1, 1, 1])
        result = LAST(s, 2, 0)
        assert result.iloc[2] == False
        assert result.iloc[4] == True

    def test_last_with_gap(self):
        s = pd.Series([1, 0, 1, 1])
        result = LAST(s, 1, 0)
        assert result.iloc[0] == True
        assert result.iloc[1] == False


class TestScaleOperator:
    def test_scale_multiindex(self):
        dates = ["2024-01-01", "2024-01-01", "2024-01-02", "2024-01-02"]
        symbols = ["A", "B", "A", "B"]
        values = [1.0, 4.0, 5.0, 9.0]
        idx = pd.MultiIndex.from_arrays([dates, symbols], names=["date", "symbol"])
        s = pd.Series(values, index=idx)
        result = SCALE(s)
        assert -1.0 <= result.min() <= result.max() <= 1.0


class TestDelayOperator:
    def test_delay_multiindex(self):
        dates = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-01", "2024-01-02", "2024-01-03"]
        symbols = ["A", "A", "A", "B", "B", "B"]
        values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
        idx = pd.MultiIndex.from_arrays([dates, symbols], names=["date", "symbol"])
        s = pd.Series(values, index=idx)
        result = DELAY(s, 1)
        assert pd.isna(result.iloc[0])
        assert result.iloc[1] == 1.0
