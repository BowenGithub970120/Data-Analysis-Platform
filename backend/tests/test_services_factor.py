"""
Tests for FactorService
"""

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest


class TestFactorServiceHelpers:
    """Test helper functions in factor_service.py"""

    def test_build_prices_and_factors(self):
        """Test _build_prices_and_factors"""
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        mock_engine.get_kline_data.return_value = pd.DataFrame(
            {"date": ["2024-01-01", "2024-01-02", "2024-01-03"], "close": [10.0, 11.0, 12.0]}
        )
        mock_engine.compute_factor.return_value = pd.Series([1.0, 1.5, 2.0])

        prices, factors, valid_symbols = _build_prices_and_factors(mock_engine, ["000001.SZ"], "1d", 100, "test_factor")

        assert len(prices) == 3
        assert len(factors) == 3
        assert "000001.SZ" in valid_symbols

    def test_build_prices_and_factors_empty_df(self):
        """Test _build_prices_and_factors handles empty DataFrame"""
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        mock_engine.get_kline_data.return_value = pd.DataFrame()

        prices, factors, valid_symbols = _build_prices_and_factors(mock_engine, ["000001.SZ"], "1d", 100, "test_factor")

        assert prices == []
        assert factors == []
        assert valid_symbols == []

    def test_build_prices_and_factors_no_factor(self):
        """Test _build_prices_and_factors handles None factor"""
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        mock_engine.get_kline_data.return_value = pd.DataFrame({"date": ["2024-01-01"], "close": [10.0]})
        mock_engine.compute_factor.return_value = None

        prices, factors, valid_symbols = _build_prices_and_factors(mock_engine, ["000001.SZ"], "1d", 100, "test_factor")

        assert prices == []
        assert factors == []
        assert valid_symbols == []


class TestRunRealFactorSeries:
    """Test run_real_factor_series function"""

    def test_run_real_factor_series_insufficient_symbols(self):
        """Test run_real_factor_series with < 2 symbols raises"""
        from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

        with pytest.raises(ValueError, match="至少需要 2 个有效标的"):
            run_real_factor_series(["000001.SZ"], "1d", 100, "factor")


class TestFactorServiceClass:
    """Test FactorService class methods"""

    def test_get_factor_catalog(self):
        """Test get_factor_catalog returns catalog"""
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        service = FactorService()

        with patch("backend.src.apps.strategies.infrastructure.factors.get_unified_registry") as mock_registry:
            mock_reg_inst = MagicMock()
            mock_reg_inst.get_catalog.return_value = [
                {"name": "factor1", "value": "factor1", "implemented": True},
                {"name": "factor2", "value": "factor2", "implemented": False},
            ]
            mock_registry.return_value = mock_reg_inst

            with patch.object(service, "list_factor_definitions", return_value={"items": []}):
                result = service.get_factor_catalog()

                assert "data" in result
                assert result["data"]["total"] == 2
                assert result["data"]["implemented"] == 1

    def test_get_engine_status_available(self):
        """Test get_engine_status when available"""
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        service = FactorService()

        with (
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine") as mock_engine_class,
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", True),
        ):
            mock_engine = MagicMock()
            mock_engine.available = True
            mock_engine_class.return_value = mock_engine

            result = service.get_engine_status()

            assert result["data"]["available"] is True

    def test_get_engine_status_not_available(self):
        """Test get_engine_status when not available"""
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        service = FactorService()

        with (
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine") as mock_engine_class,
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False),
        ):
            mock_engine = MagicMock()
            mock_engine.available = False
            mock_engine_class.return_value = mock_engine

            result = service.get_engine_status()

            assert result["data"]["available"] is False

    def test_get_engine_status_error(self):
        """Test get_engine_status handles error"""
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine") as mock_engine_class:
            mock_engine_class.side_effect = Exception("Init failed")

            result = service.get_engine_status()

            assert result["data"]["available"] is False
            assert "error" in result

    def test_get_demo_data_not_available(self):
        """Test get_demo_data raises when engine unavailable"""
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine") as mock_get_engine:
            mock_engine = MagicMock()
            mock_engine.available = False
            mock_get_engine.return_value = mock_engine

            with pytest.raises(RuntimeError, match="Alphalens 库未安装"):
                service.get_demo_data()


class TestExportFactorPDF:
    """Test export_factor_pdf function"""

    def test_export_factor_pdf_basic(self):
        """Test export_factor_pdf generates PDF"""
        from backend.src.apps.strategies.infrastructure.factor.pdf_export import export_factor_pdf

        result = export_factor_pdf(factor_name="test_factor", symbol="000001.SZ", period="1d")

        assert "pdf_base64" in result
        assert "filename" in result
        assert "test_factor" in result["filename"]

    def test_export_factor_pdf_with_ic_stats(self):
        """Test export_factor_pdf includes IC stats"""
        from backend.src.apps.strategies.infrastructure.factor.pdf_export import export_factor_pdf

        result = export_factor_pdf(
            factor_name="test_factor", symbol="000001.SZ", period="1d", ic_stats={"ic_mean": 0.05, "ic_ir": 1.2}
        )

        assert "pdf_base64" in result
        assert len(result["pdf_base64"]) > 0

    def test_export_factor_pdf_with_factor_stats(self):
        """Test export_factor_pdf includes factor stats"""
        from backend.src.apps.strategies.infrastructure.factor.pdf_export import export_factor_pdf

        result = export_factor_pdf(
            factor_name="test_factor",
            symbol="000001.SZ",
            period="1d",
            factor_stats=[{"name": "mean", "value": 0.5}, {"name": "std", "value": 0.2}],
        )

        assert "pdf_base64" in result

    def test_export_factor_pdf_with_ic_series(self):
        """Test export_factor_pdf includes IC series"""
        from backend.src.apps.strategies.infrastructure.factor.pdf_export import export_factor_pdf

        result = export_factor_pdf(
            factor_name="test_factor", symbol="000001.SZ", period="1d", ic_series=[0.05, 0.06, 0.04, 0.07, 0.08]
        )

        assert "pdf_base64" in result


class TestFactorServiceSingleton:
    """Test singleton functionality"""

    def test_get_factor_service(self):
        """Test get_factor_service returns singleton"""
        # Reset singleton
        import backend.src.apps.strategies.infrastructure.factor_service as module
        from backend.src.apps.strategies.infrastructure.factor_service import get_factor_service

        module._factor_service_instance = None

        service1 = get_factor_service()
        service2 = get_factor_service()

        assert service1 is service2
        assert isinstance(service1, module.FactorService)
