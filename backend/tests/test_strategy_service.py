"""StrategyService 单元测试"""

from unittest.mock import MagicMock

from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService


class TestStrategyService:
    def test_init_with_repos(self):
        mock_strategy_repo = MagicMock()
        mock_version_repo = MagicMock()
        svc = StrategyService(strategy_repo=mock_strategy_repo, version_repo=mock_version_repo)
        assert svc is not None
