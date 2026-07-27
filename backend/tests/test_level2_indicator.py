"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.operators.level2_indicator — 技术指标算子
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.operators.level2_indicator import (
    ASI,
    ATR,
    BBI,
    BIAS,
    BOLL,
    BRAR,
    CCI,
    DFMA,
    DMI,
    DPO,
    EMV,
    EXPMA,
    KDJ,
    KTN,
    MACD,
    MASS,
    MFI,
    MTM,
    OBV,
    PSY,
    ROC,
    RSI,
    TAQ,
    TRIX,
    WR,
)


@pytest.fixture
def multiindex_data():
    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=60, freq="B")
    symbols = ["A", "B", "C"]
    idx = pd.MultiIndex.from_product([dates, symbols], names=["date", "symbol"])
    n = len(dates) * 3
    close = pd.Series(np.cumsum(np.random.randn(n) * 0.3) + 50, index=idx, name="close")
    high = close + pd.Series(np.abs(np.random.randn(n)) * 2, index=idx)
    low = close - pd.Series(np.abs(np.random.randn(n)) * 2, index=idx)
    open_ = close.shift(1).fillna(close)
    volume = pd.Series(np.random.randint(10000, 100000, n), index=idx)
    return {
        "close": close.astype(float),
        "high": high.astype(float),
        "low": low.astype(float),
        "open": open_.astype(float),
        "volume": volume.astype(float),
    }


@pytest.fixture
def c(multiindex_data):
    return multiindex_data["close"]


@pytest.fixture
def h(multiindex_data):
    return multiindex_data["high"]


@pytest.fixture
def l(multiindex_data):
    return multiindex_data["low"]


@pytest.fixture
def o(multiindex_data):
    return multiindex_data["open"]


@pytest.fixture
def v(multiindex_data):
    return multiindex_data["volume"]


class TestTrendIndicators:
    def test_macd_returns_triple(self, c):
        dif, dea, hist = MACD(c)
        assert isinstance(dif, pd.Series)
        assert isinstance(dea, pd.Series)
        assert isinstance(hist, pd.Series)
        assert len(dif) == len(c)
        assert len(dea) == len(c)

    def test_dmi(self, c, h, l):
        result = DMI(c, h, l)
        assert isinstance(result, pd.Series)

    def test_trix(self, c):
        result = TRIX(c)
        assert isinstance(result, pd.Series)

    def test_expma(self, c):
        result = EXPMA(c)
        assert isinstance(result, pd.Series)

    def test_dfma(self, c):
        result = DFMA(c)
        assert isinstance(result, pd.Series)


class TestOscillatorIndicators:
    def test_kdj(self, c, h, l):
        result = KDJ(c, h, l)
        assert isinstance(result, pd.Series)

    def test_rsi(self, c):
        result = RSI(c)
        assert isinstance(result, pd.Series)

    def test_wr(self, c, h, l):
        result = WR(c, h, l)
        assert isinstance(result, pd.Series)

    def test_cci(self, c, h, l):
        result = CCI(c, h, l)
        assert isinstance(result, pd.Series)

    def test_bias(self, c):
        result = BIAS(c)
        assert isinstance(result, pd.Series)

    def test_psy(self, c):
        result = PSY(c)
        assert isinstance(result, pd.Series)


class TestChannelIndicators:
    def test_boll(self, c):
        result = BOLL(c)
        assert isinstance(result, pd.Series)

    def test_atr(self, c, h, l):
        result = ATR(c, h, l)
        assert isinstance(result, pd.Series)

    def test_ktn(self, c, h, l):
        result = KTN(c, h, l)
        assert isinstance(result, pd.Series)

    def test_taq(self, h, l):
        result = TAQ(h, l, 14)
        assert isinstance(result, pd.Series)

    def test_bbi(self, c):
        result = BBI(c)
        assert isinstance(result, pd.Series)


class TestVolumeIndicators:
    def test_obv(self, c, v):
        result = OBV(c, v)
        assert isinstance(result, pd.Series)

    def test_mfi(self, c, h, l, v):
        result = MFI(c, h, l, v)
        assert isinstance(result, pd.Series)

    def test_emv(self, h, l, v):
        result = EMV(h, l, v)
        assert isinstance(result, pd.Series)


class TestMomentumIndicators:
    def test_mtm(self, c):
        result = MTM(c)
        assert isinstance(result, pd.Series)

    def test_roc(self, c):
        result = ROC(c)
        assert isinstance(result, pd.Series)

    def test_dpo(self, c):
        result = DPO(c)
        assert isinstance(result, pd.Series)

    def test_brar(self, o, c, h, l):
        result = BRAR(o, c, h, l)
        assert isinstance(result, pd.Series)

    def test_mass(self, h, l):
        result = MASS(h, l)
        assert isinstance(result, pd.Series)

    def test_asi(self, o, c, h, l):
        result = ASI(o, c, h, l)
        assert isinstance(result, pd.Series)
        assert len(result) == len(c)
