"""
Tests for StrategyService
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException


class TestStrategyServiceWithMocks:
    """Test StrategyService with mocked repositories"""

    @pytest.fixture
    def mock_strategies_repo(self):
        """Create a mock strategy repository"""
        mock = MagicMock()
        mock.list_strategies.return_value = ([], 0)
        mock.serialize.return_value = {"id": "test", "name": "Test"}
        return mock

    @pytest.fixture
    def mock_versions_repo(self):
        """Create a mock version repository"""
        mock = MagicMock()
        mock.list_versions.return_value = []
        mock.serialize.return_value = {"id": "v1", "version_name": "v1"}
        return mock

    def test_get_strategy_registry_success(self, mock_strategies_repo, mock_versions_repo):
        """Test get_strategy_registry success"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with (
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
            ) as mock_get_list,
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_get_lib,
        ):
            mock_get_list.return_value = [{"name": "SMA", "id": "sma", "params": []}]
            mock_get_lib.return_value = [{"name": "Lib SMA", "id": "lib_sma"}]

            result = service.get_strategy_registry()

            assert result["ok"] is True
            assert "total" in result
            assert "sources" in result

    def test_get_strategy_registry_filter_category(self, mock_strategies_repo, mock_versions_repo):
        """Test get_strategy_registry with category filter"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with (
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
            ) as mock_get_list,
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_get_lib,
        ):
            mock_get_list.return_value = [
                {"name": "SMA", "id": "sma", "category": "trend", "params": []},
                {"name": "MeanRev", "id": "meanrev", "category": "mean_reversion", "params": []},
            ]
            mock_get_lib.return_value = []

            result = service.get_strategy_registry(category="trend")

            assert result["ok"] is True
            assert all(s.get("category") == "trend" for s in result["data"])

    def test_get_strategy_registry_filter_source(self, mock_strategies_repo, mock_versions_repo):
        """Test get_strategy_registry with source filter"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with (
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
            ) as mock_get_list,
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_get_lib,
        ):
            mock_get_list.return_value = [{"name": "Built-in", "source": "builtin", "params": []}]
            mock_get_lib.return_value = [{"name": "Library", "source": "library"}]

            result = service.get_strategy_registry(source="builtin")

            assert all(s.get("source") == "builtin" for s in result["data"])

    def test_get_strategy_registry_filter_keyword(self, mock_strategies_repo, mock_versions_repo):
        """Test get_strategy_registry with keyword filter"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with (
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
            ) as mock_get_list,
            patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_get_lib,
        ):
            mock_get_list.return_value = [
                {"name": "SMA Crossover", "id": "sma", "description": "Trend", "params": []},
                {"name": "RSI", "id": "rsi", "description": "Mean Reversion", "params": []},
            ]
            mock_get_lib.return_value = []

            result = service.get_strategy_registry(keyword="crossover")

            assert len(result["data"]) == 1
            assert "SMA" in result["data"][0]["name"]

    def test_get_strategy_registry_error(self, mock_strategies_repo, mock_versions_repo):
        """Test get_strategy_registry handles error"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
        ) as mock_get_list:
            mock_get_list.side_effect = Exception("Load failed")

            with pytest.raises(HTTPException) as exc_info:
                service.get_strategy_registry()

            assert exc_info.value.status_code == 500

    def test_get_bridge_library_strategies_success(self, mock_strategies_repo, mock_versions_repo):
        """Test get_bridge_library_strategies success"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.list_migration_strategies"
        ) as mock_list:
            mock_list.return_value = [{"id": "bridge1"}]

            result = service.get_bridge_library_strategies()

            assert "data" in result

    def test_get_bridge_library_strategies_error(self, mock_strategies_repo, mock_versions_repo):
        """Test get_bridge_library_strategies handles error"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.list_migration_strategies"
        ) as mock_list:
            mock_list.side_effect = Exception("Load failed")

            with pytest.raises(HTTPException) as exc_info:
                service.get_bridge_library_strategies()

            assert exc_info.value.status_code == 500

    def test_get_bridge_library_strategy_found(self, mock_strategies_repo, mock_versions_repo):
        """Test get_bridge_library_strategy found"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.get_migration_strategy"
        ) as mock_get:
            mock_get.return_value = {"id": "bridge1", "code": "print('hi')"}

            result = service.get_bridge_library_strategy("bridge1")

            assert "data" in result

    def test_get_bridge_library_strategy_not_found(self, mock_strategies_repo, mock_versions_repo):
        """Test get_bridge_library_strategy not found"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.get_migration_strategy"
        ) as mock_get:
            mock_get.return_value = None

            with pytest.raises(HTTPException) as exc_info:
                service.get_bridge_library_strategy("nonexistent")

            assert exc_info.value.status_code == 404

    def test_list_strategies(self, mock_strategies_repo, mock_versions_repo):
        """Test list_strategies"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_strategies_repo.list_strategies.return_value = ([MagicMock(id="1", name="S1")], 1)
        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal"):
            result = service.list_strategies("user-1")

            assert "data" in result
            assert "total" in result

    def test_list_strategies_with_filters(self, mock_strategies_repo, mock_versions_repo):
        """Test list_strategies with filters"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_strategies_repo.list_strategies.return_value = ([], 0)
        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal"):
            _result = service.list_strategies("user-1", status="active", asset_class="stock", limit=20, offset=10)

            mock_strategies_repo.list_strategies.assert_called_once()

    def test_get_strategy_found(self, mock_strategies_repo, mock_versions_repo):
        """Test get_strategy found"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_strategies_repo.get_by_id.return_value = MagicMock(id="123")
        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal"):
            result = service.get_strategy("123", "user-1")

            assert "data" in result

    def test_get_strategy_not_found(self, mock_strategies_repo, mock_versions_repo):
        """Test get_strategy not found"""
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_strategies_repo.get_by_id.return_value = None
        service = StrategyService(mock_strategies_repo, mock_versions_repo)

        with patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal"):
            with pytest.raises(HTTPException) as exc_info:
                service.get_strategy("nonexistent", "user-1")

            assert exc_info.value.status_code == 404


class TestStrategyServiceSingleton:
    """Test singleton functionality"""

    def test_get_strategy_service(self):
        """Test get_strategy_service returns instance"""
        from backend.src.apps.strategies.infrastructure.strategy_service import get_strategy_service

        with (
            patch(
                "backend.src.apps.strategies.infrastructure.strategy_service.get_strategy_repository"
            ) as mock_get_repo,
            patch(
                "backend.src.apps.strategies.infrastructure.strategy_service.get_strategy_version_repository"
            ) as mock_get_ver,
        ):
            mock_get_repo.return_value = MagicMock()
            mock_get_ver.return_value = MagicMock()

            service = get_strategy_service()

            assert service is not None
