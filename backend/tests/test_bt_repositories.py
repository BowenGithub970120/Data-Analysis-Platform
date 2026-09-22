"""repositories 模块测试（strategy_repository）。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging
from unittest.mock import MagicMock

logger = logging.getLogger(__name__)


# --- repositories tests ---


class TestNormalizeAssetClass:
    def test_future_to_futures(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("future") == "futures"

    def test_option_to_options(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("option") == "options"

    def test_none_defaults_stock(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class(None) == "stock"

    def test_empty_defaults_stock(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("") == "stock"

    def test_passthrough(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("futures") == "futures"


class TestStrategyRepositorySerialize:
    def test_serialize_strategy(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import _serialize_strategy

        mock_strategy = MagicMock()
        mock_strategy.id = "test-id"
        mock_strategy.user_id = "user-1"
        mock_strategy.name = "Test Strategy"
        mock_strategy.description = "desc"
        mock_strategy.code = "code"
        mock_strategy.params = "{}"
        mock_strategy.asset_class = "stock"
        mock_strategy.status = "draft"
        mock_strategy.tags = "[]"
        mock_strategy.template_id = None
        mock_strategy.latest_evaluation = None
        mock_strategy.score = None
        mock_strategy.created_at = "2024-01-01"
        mock_strategy.updated_at = "2024-01-01"
        result = _serialize_strategy(mock_strategy)
        assert result["id"] == "test-id"
        assert result["asset_class"] == "stock"
        assert result["status"] == "draft"


class TestStrategyVersionRepositorySerialize:
    def test_serialize_version(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import _serialize_version

        mock_version = MagicMock()
        mock_version.id = "v-id"
        mock_version.strategy_id = "s-id"
        mock_version.version_name = "v1.0"
        mock_version.code = "print('hello')"
        mock_version.params = "{}"
        mock_version.summary = "Initial version"
        mock_version.is_default = 1
        mock_version.created_at = "2024-01-01"
        result = _serialize_version(mock_version)
        assert result["id"] == "v-id"
        assert result["is_default"] is True


class TestStrategyVersionCompare:
    def test_compare_versions(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        v1 = MagicMock()
        v1.id = "v1-abcdefgh"
        v1.version_name = "v1.0"
        v1.code = "line1\nline2\n"
        v1.params = '{"period": 10}'
        v2 = MagicMock()
        v2.id = "v2-ijklmnop"
        v2.version_name = "v2.0"
        v2.code = "line1\nline3\n"
        v2.params = '{"period": 20}'
        result = repo.compare_versions(v1, v2)
        assert "code_diff" in result
        assert "params_diff" in result
        assert result["from_version"]["id"] == "v1-abcdefgh"
        assert len(result["params_diff"]) == 1


class TestStrategyRepositoryGetters:
    def test_get_by_id(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        result = repo.get_by_id(mock_db, "id-1", "user-1")
        assert result is None
