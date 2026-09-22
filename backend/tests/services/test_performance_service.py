"""
Unit tests for PerformanceService helper functions.

The pyfolio_integration module is mocked — we test:
 1. _equity_to_returns  — pure pandas logic
 2. _trades_to_df       — pure pandas logic
 3. _params_hash        — pure string/hash logic
 4. PerformanceService methods — delegate to mocked pyfolio functions
"""

from __future__ import annotations

from unittest.mock import patch

import pandas as pd
import pytest

from backend.src.apps.backtest.infrastructure.performance_service import (
    PerformanceService,
    _equity_to_returns,
    _params_hash,
    _trades_to_df,
    get_performance_service,
)
from backend.src.shared.schemas.profit import EquityPoint, TradeRecord

# ── _equity_to_returns ────────────────────────────────────────────────────


class TestEquityToReturns:
    def test_empty_list_returns_empty_series(self):
        result = _equity_to_returns([], initial_capital=100_000.0)
        assert isinstance(result, pd.Series)
        assert len(result) == 0

    def test_nav_mode_small_values(self):
        """Values < 10 are treated as NAV (net asset value)."""
        points = [
            EquityPoint(date="2025-01-01", value=1.0),
            EquityPoint(date="2025-01-02", value=1.05),
            EquityPoint(date="2025-01-03", value=1.10),
        ]
        result = _equity_to_returns(points, initial_capital=100_000.0)
        assert len(result) == 2  # pct_change drops first element
        assert result.iloc[0] == pytest.approx(0.05, rel=1e-3)

    def test_amount_mode_converts_to_nav(self):
        """Values >= 10 are treated as absolute amounts."""
        points = [
            EquityPoint(date="2025-01-01", value=100_000.0),
            EquityPoint(date="2025-01-02", value=110_000.0),
        ]
        result = _equity_to_returns(points, initial_capital=100_000.0)
        assert len(result) == 1
        assert result.iloc[0] == pytest.approx(0.10, rel=1e-3)

    def test_single_point_returns_empty(self):
        points = [EquityPoint(date="2025-01-01", value=100_000.0)]
        result = _equity_to_returns(points, initial_capital=100_000.0)
        assert len(result) == 0


# ── _trades_to_df ─────────────────────────────────────────────────────────


class TestTradesToDf:
    def test_none_returns_none(self):
        assert _trades_to_df(None) is None

    def test_empty_list_returns_none(self):
        assert _trades_to_df([]) is None

    def test_valid_trades_return_dataframe(self):
        trades = [
            TradeRecord(date="2025-01-01", symbol="AAPL", amount=1000.0, price=150.0, volume=6.67, side="buy"),
            TradeRecord(date="2025-01-02", symbol="AAPL", amount=1000.0, price=155.0, volume=6.45, side="sell"),
        ]
        df = _trades_to_df(trades)
        assert df is not None
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2

    def test_date_set_as_index(self):
        trades = [TradeRecord(date="2025-03-15", symbol="X", amount=500.0, price=10.0, volume=50.0, side="buy")]
        df = _trades_to_df(trades)
        assert df.index.dtype == "datetime64[ns]" or str(df.index.dtype).startswith("datetime")


# ── _params_hash ──────────────────────────────────────────────────────────


class TestParamsHash:
    def test_returns_string(self):
        h = _params_hash({"a": 1})
        assert isinstance(h, str)
        assert len(h) == 32  # MD5 hex

    def test_same_input_same_hash(self):
        d = {"key": "value", "num": 42}
        assert _params_hash(d) == _params_hash(d)

    def test_different_input_different_hash(self):
        assert _params_hash({"a": 1}) != _params_hash({"a": 2})

    def test_key_order_independent(self):
        d1 = {"b": 2, "a": 1}
        d2 = {"a": 1, "b": 2}
        assert _params_hash(d1) == _params_hash(d2)


# ── PerformanceService methods ────────────────────────────────────────────


@pytest.fixture()
def svc():
    return PerformanceService()


def _make_equity(n=5, start=100_000.0, step=1_000.0):
    """Helper to build n equity points."""
    import datetime

    base = datetime.date(2025, 1, 1)
    return [EquityPoint(date=(base + datetime.timedelta(days=i)).isoformat(), value=start + i * step) for i in range(n)]


class TestComputeReport:
    def test_raises_on_empty_equity(self, svc):
        from backend.src.shared.schemas.profit import PerformanceRequest

        req = PerformanceRequest(equity_curve=[], initial_capital=100_000.0)
        with pytest.raises(ValueError, match="数据不足"):
            svc.compute_report(req)

    def test_delegates_to_pyfolio(self, svc):
        from backend.src.shared.schemas.profit import PerformanceRequest

        req = PerformanceRequest(equity_curve=_make_equity(10), initial_capital=100_000.0)
        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_performance_report",
            return_value={"sharpe": 1.2},
        ) as mock_fn:
            result = svc.compute_report(req)
        mock_fn.assert_called_once()
        assert result["sharpe"] == 1.2


class TestComputeRolling:
    def test_raises_on_empty_equity(self, svc):
        from backend.src.shared.schemas.profit import RollingMetricsRequest

        req = RollingMetricsRequest(equity_curve=[], initial_capital=100_000.0)
        with pytest.raises(ValueError):
            svc.compute_rolling(req)

    def test_delegates_to_pyfolio(self, svc):
        from backend.src.shared.schemas.profit import RollingMetricsRequest

        req = RollingMetricsRequest(equity_curve=_make_equity(10), initial_capital=100_000.0, window=21)
        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_rolling_metrics",
            return_value={"rolling_sharpe": []},
        ) as mock_fn:
            result = svc.compute_rolling(req)  # noqa: F841
        mock_fn.assert_called_once()


class TestComputeMetricsOnly:
    def test_raises_on_empty_equity(self, svc):
        from backend.src.shared.schemas.profit import RollingMetricsRequest

        req = RollingMetricsRequest(equity_curve=[], initial_capital=100_000.0)
        with pytest.raises(ValueError):
            svc.compute_metrics_only(req)

    def test_delegates_to_pyfolio(self, svc):
        from backend.src.shared.schemas.profit import RollingMetricsRequest

        req = RollingMetricsRequest(equity_curve=_make_equity(10), initial_capital=100_000.0)
        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_perf_stats",
            return_value={"annual_return": 0.15},
        ) as mock_fn:  # noqa: F841
            result = svc.compute_metrics_only(req)
        assert result["annual_return"] == 0.15


class TestComputeFactorExposure:
    def test_raises_on_empty_equity(self, svc):
        from backend.src.shared.schemas.profit import FactorExposureRequest

        req = FactorExposureRequest(equity_curve=[], initial_capital=100_000.0)
        with pytest.raises(ValueError):
            svc.compute_factor_exposure(req)

    def test_delegates_to_pyfolio(self, svc):
        from backend.src.shared.schemas.profit import FactorExposureRequest

        req = FactorExposureRequest(equity_curve=_make_equity(10), initial_capital=100_000.0)
        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_factor_exposure",
            return_value={"betas": {}},
        ) as mock_fn:
            result = svc.compute_factor_exposure(req)  # noqa: F841
        mock_fn.assert_called_once()


# ── singleton ─────────────────────────────────────────────────────────────


class TestGetPerformanceService:
    def test_returns_instance(self):
        import backend.src.apps.backtest.infrastructure.performance_service as mod

        mod._performance_service = None
        s = get_performance_service()
        assert isinstance(s, PerformanceService)
        mod._performance_service = None

    def test_singleton(self):
        import backend.src.apps.backtest.infrastructure.performance_service as mod

        mod._performance_service = None
        s1 = get_performance_service()
        s2 = get_performance_service()
        assert s1 is s2
        mod._performance_service = None
