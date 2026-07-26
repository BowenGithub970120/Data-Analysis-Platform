"""MarketInsight Service 层单元测试"""

from unittest.mock import patch

import pytest

from backend.src.apps.market_data.infrastructure.market_insight_service import (
    MarketInsightService,
    get_market_insight_service,
)


class TestMarketInsightService:
    """测试 MarketInsightService 层"""

    @pytest.fixture
    def service(self):
        return MarketInsightService()

    def test_service_init(self, service):
        assert isinstance(service, MarketInsightService)

    def test_get_available_indicators_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.get_available_indicators",
            return_value=["pvol", "rsi", "macd"],
        ) as mock:
            result = service.get_available_indicators()
            assert result == ["pvol", "rsi", "macd"]
            mock.assert_called_once()

    def test_get_source_config_public_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.get_market_insight_source_config_public",
            return_value={"excel_path": "/data/source.xlsx", "last_synced_at": "2024-01-01"},
        ) as mock:
            result = service.get_source_config_public()
            assert result["excel_path"] == "/data/source.xlsx"
            mock.assert_called_once()

    def test_get_runtime_config_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.get_market_insight_runtime_config",
            return_value={"horizon": 3},
        ) as mock:
            result = service.get_runtime_config()
            assert result["horizon"] == 3
            mock.assert_called_once()

    def test_set_runtime_config_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.set_market_insight_runtime_config",
            return_value={"saved": True},
        ) as mock:
            result = service.set_runtime_config({"horizon": 6})
            assert result["saved"] is True
            mock.assert_called_once_with({"horizon": 6})

    def test_get_history_table_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.get_market_insight_history_table",
            return_value={"items": [], "total": 0},
        ) as mock:
            result = service.get_history_table(sheet_name="进口", page=1, page_size=20)
            assert "items" in result
            mock.assert_called_once()

    def test_save_forecast_version_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.save_market_insight_forecast_version",
            return_value={"version_id": "v1"},
        ) as mock:
            result = service.save_forecast_version({"forecast": 100})
            assert result["version_id"] == "v1"
            mock.assert_called_once_with({"forecast": 100})

    def test_delete_forecast_version_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.delete_market_insight_forecast_version",
            return_value={"deleted": True},
        ) as mock:
            result = service.delete_forecast_version("v1")
            assert result["deleted"] is True
            mock.assert_called_once_with("v1")

    def test_calculate_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.calculate_market_insight",
            return_value={"report": {"total": 1000}},
        ) as mock:
            result = service.calculate(horizon=3, history_window=24)
            assert "report" in result
            mock.assert_called_once()

    def test_calculate_factor_analysis_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.calculate_factor_analysis",
            return_value={"components": []},
        ) as mock:
            result = service.calculate_factor_analysis(method="pca", variables=["price", "volume"], n_components=2)
            assert "components" in result
            mock.assert_called_once()

    def test_diagnose_factor_data_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.diagnose_factor_data",
            return_value={"missing_rate": 0.05},
        ) as mock:
            result = service.diagnose_factor_data(variables=["price", "volume"], history_window=36)
            assert "missing_rate" in result
            mock.assert_called_once()

    def test_analyze_excel_structure_delegates(self, service):
        with patch(
            "backend.src.apps.market_data.infrastructure.market_insight_service.analyze_excel_structure",
            return_value={"sheet_name": "Sheet1", "columns": []},
        ) as mock:
            result = service.analyze_excel_structure("/tmp/test.xlsx", "Sheet1")
            assert result["sheet_name"] == "Sheet1"
            mock.assert_called_once_with("/tmp/test.xlsx", "Sheet1")


class TestMarketInsightServiceSingleton:
    """测试单例注入模式"""

    def test_get_service_returns_singleton(self):
        s1 = get_market_insight_service()
        s2 = get_market_insight_service()
        assert s1 is s2
