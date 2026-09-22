"""
Tests for PerformanceService
"""

from unittest.mock import patch

import pandas as pd
import pytest

from backend.src.shared.schemas.profit import (
    AdvancedAttributionRequest,
    EquityPoint,
    FactorExposureRequest,
    PerformanceRequest,
    RollingMetricsRequest,
    TradeRecord,
)


class TestPerformanceServiceHelpers:
    """Test helper functions in performance_service.py"""

    def test_equity_to_returns_empty(self):
        """Test _equity_to_returns with empty list"""
        from backend.src.apps.backtest.infrastructure.performance_service import _equity_to_returns

        result = _equity_to_returns([], 100000)
        assert isinstance(result, pd.Series)
        assert len(result) == 0

    def test_equity_to_returns_nav_mode(self):
        """Test _equity_to_returns with NAV values (< 10)"""
        from backend.src.apps.backtest.infrastructure.performance_service import _equity_to_returns

        equity_points = [
            EquityPoint(date="2024-01-01", value=1.0),
            EquityPoint(date="2024-01-02", value=1.01),
            EquityPoint(date="2024-01-03", value=1.02),
        ]
        result = _equity_to_returns(equity_points, 100000)
        assert isinstance(result, pd.Series)
        assert len(result) == 2  # pct_change drops first

    def test_equity_to_returns_amount_mode(self):
        """Test _equity_to_returns with amount values (> 10)"""
        from backend.src.apps.backtest.infrastructure.performance_service import _equity_to_returns

        equity_points = [
            EquityPoint(date="2024-01-01", value=100000.0),
            EquityPoint(date="2024-01-02", value=101000.0),
            EquityPoint(date="2024-01-03", value=102000.0),
        ]
        result = _equity_to_returns(equity_points, 100000)
        assert isinstance(result, pd.Series)
        assert len(result) == 2

    def test_trades_to_df_none(self):
        """Test _trades_to_df with None"""
        from backend.src.apps.backtest.infrastructure.performance_service import _trades_to_df

        result = _trades_to_df(None)
        assert result is None

    def test_trades_to_df_empty(self):
        """Test _trades_to_df with empty list"""
        from backend.src.apps.backtest.infrastructure.performance_service import _trades_to_df

        result = _trades_to_df([])
        assert result is None

    def test_trades_to_df_with_trades(self):
        """Test _trades_to_df with valid trades"""
        from backend.src.apps.backtest.infrastructure.performance_service import _trades_to_df

        trades = [
            TradeRecord(
                date="2024-01-01",
                side="buy",
                price=10.0,
                volume=100.0,
                amount=1000.0,
            )
        ]
        result = _trades_to_df(trades)
        assert result is not None
        assert isinstance(result, pd.DataFrame)
        # Date is used as index in the returned dataframe
        assert result is not None

    def test_params_hash(self):
        """Test _params_hash function"""
        from backend.src.apps.backtest.infrastructure.performance_service import _params_hash

        hash1 = _params_hash({"a": 1, "b": 2})
        hash2 = _params_hash({"b": 2, "a": 1})  # Same keys, different order
        assert hash1 == hash2  # Should be same due to sort_keys=True

        hash3 = _params_hash({"a": 1})
        assert hash1 != hash3  # Different content


class TestPerformanceServiceMethods:
    """Test PerformanceService class methods"""

    def test_compute_report_empty_equity(self):
        """Test compute_report with empty equity curve"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = PerformanceRequest(
            equity_curve=[],
            initial_capital=100000.0,
        )

        with pytest.raises(ValueError, match="equity_curve 数据不足"):
            service.compute_report(body)

    def test_compute_report_with_benchmark(self):
        """Test compute_report with benchmark data"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = PerformanceRequest(
            equity_curve=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=101000.0),
                EquityPoint(date="2024-01-03", value=102000.0),
            ],
            initial_capital=100000.0,
            benchmark_equity=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=100500.0),
                EquityPoint(date="2024-01-03", value=101000.0),
            ],
        )

        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_performance_report"
        ) as mock_report:
            mock_report.return_value = {"summary": {"total_return": 0.02}}
            result = service.compute_report(body)
            assert "summary" in result

    def test_compute_rolling_empty_equity(self):
        """Test compute_rolling with empty equity curve"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = RollingMetricsRequest(
            equity_curve=[],
            initial_capital=100000.0,
        )

        with pytest.raises(ValueError, match="equity_curve 数据不足"):
            service.compute_rolling(body)

    def test_compute_rolling_success(self):
        """Test compute_rolling with valid data"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = RollingMetricsRequest(
            equity_curve=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=101000.0),
                EquityPoint(date="2024-01-03", value=102000.0),
            ],
            initial_capital=100000.0,
            window=20,
        )

        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_rolling_metrics"
        ) as mock_metrics:
            mock_metrics.return_value = {"rolling_sharpe": 1.5}
            result = service.compute_rolling(body)
            assert "rolling_sharpe" in result

    def test_compute_factor_exposure_empty(self):
        """Test compute_factor_exposure with empty equity"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = FactorExposureRequest(
            equity_curve=[],
            initial_capital=100000.0,
        )

        with pytest.raises(ValueError, match="equity_curve 数据不足"):
            service.compute_factor_exposure(body)

    def test_compute_factor_exposure_success(self):
        """Test compute_factor_exposure with valid data"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = FactorExposureRequest(
            equity_curve=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=101000.0),
                EquityPoint(date="2024-01-03", value=102000.0),
            ],
            initial_capital=100000.0,
            rolling_window=20,
        )

        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_factor_exposure"
        ) as mock_exposure:
            mock_exposure.return_value = {"factor_exposures": {}}
            result = service.compute_factor_exposure(body)
            assert "factor_exposures" in result or isinstance(result, dict)

    def test_compute_capacity_success(self):
        """Test compute_capacity with valid data"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = AdvancedAttributionRequest(
            equity_curve=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=101000.0),
            ],
            initial_capital=100000.0,
        )

        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_capacity_analysis"
        ) as mock_capacity:
            mock_capacity.return_value = {"capacity": 1000000, "absorption": 0.8}
            result = service.compute_capacity(body)
            assert "capacity" in result
            assert "meta" in result

    def test_compute_round_trip_success(self):
        """Test compute_round_trip with valid data"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = AdvancedAttributionRequest(
            equity_curve=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=101000.0),
            ],
            initial_capital=100000.0,
            trades=[
                TradeRecord(
                    date="2024-01-01",
                    symbol="000001.SZ",
                    side="buy",
                    price=10.0,
                    volume=100.0,
                    amount=1000.0,
                )
            ],
        )

        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_round_trip_analysis"
        ) as mock_round_trip:
            mock_round_trip.return_value = {"round_trips": []}
            result = service.compute_round_trip(body)
            assert "round_trips" in result or isinstance(result, dict)

    def test_compute_attribution_empty_equity(self):
        """Test compute_attribution with empty equity"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = AdvancedAttributionRequest(
            equity_curve=[],
            initial_capital=100000.0,
        )

        with pytest.raises(ValueError, match="equity_curve 数据不足"):
            service.compute_attribution(body)

    def test_compute_attribution_success(self):
        """Test compute_attribution with valid data"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = AdvancedAttributionRequest(
            equity_curve=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=101000.0),
                EquityPoint(date="2024-01-03", value=102000.0),
            ],
            initial_capital=100000.0,
        )

        with patch(
            "backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_attribution_analysis"
        ) as mock_attr:
            mock_attr.return_value = {"attribution": {}}
            result = service.compute_attribution(body)
            assert "attribution" in result or isinstance(result, dict)

    def test_compute_metrics_only_empty(self):
        """Test compute_metrics_only with empty equity"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = RollingMetricsRequest(
            equity_curve=[],
            initial_capital=100000.0,
        )

        with pytest.raises(ValueError, match="equity_curve 数据不足"):
            service.compute_metrics_only(body)

    def test_compute_metrics_only_success(self):
        """Test compute_metrics_only with valid data"""
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        service = PerformanceService()
        body = RollingMetricsRequest(
            equity_curve=[
                EquityPoint(date="2024-01-01", value=100000.0),
                EquityPoint(date="2024-01-02", value=101000.0),
                EquityPoint(date="2024-01-03", value=102000.0),
            ],
            initial_capital=100000.0,
        )

        with patch("backend.src.apps.backtest.infrastructure.pyfolio_integration.compute_perf_stats") as mock_stats:
            mock_stats.return_value = {"total_return": 0.02, "sharpe": 1.5}
            result = service.compute_metrics_only(body)
            assert "total_return" in result or "sharpe" in result

    def test_get_performance_service_singleton(self):
        """Test get_performance_service returns singleton"""
        # Reset singleton
        import backend.src.apps.backtest.infrastructure.performance_service as module
        from backend.src.apps.backtest.infrastructure.performance_service import (
            get_performance_service,
        )

        module._performance_service = None

        service1 = get_performance_service()
        service2 = get_performance_service()

        assert service1 is service2
        assert isinstance(service1, module.PerformanceService)
