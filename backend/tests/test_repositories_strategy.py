"""
Tests for StrategyService
"""

from unittest.mock import MagicMock

import pytest


class TestStrategyServiceHelpers:
    """Test helper functions in strategy_repository.py"""

    def test_normalize_asset_class_future(self):
        """Test _normalize_asset_class converts 'future' to 'futures'"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("future") == "futures"

    def test_normalize_asset_class_option(self):
        """Test _normalize_asset_class converts 'option' to 'options'"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("option") == "options"

    def test_normalize_asset_class_stock(self):
        """Test _normalize_asset_class keeps 'stock' as is"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("stock") == "stock"

    def test_normalize_asset_class_none(self):
        """Test _normalize_asset_class returns 'stock' for None"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class(None) == "stock"

    def test_normalize_asset_class_preserves_other(self):
        """Test _normalize_asset_class preserves other values"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import _normalize_asset_class

        assert _normalize_asset_class("crypto") == "crypto"
        assert _normalize_asset_class("forex") == "forex"


class TestStrategyRepository:
    """Test StrategyRepository class"""

    @pytest.fixture
    def mock_strategy(self):
        """Create a mock Strategy object"""
        strategy = MagicMock()
        strategy.id = "strategy-123"
        strategy.user_id = "user-1"
        strategy.name = "Test Strategy"
        strategy.description = "A test strategy"
        strategy.code = "print('hello')"
        strategy.params = '{"period": 14}'
        strategy.asset_class = "stock"
        strategy.status = "draft"
        strategy.tags = '["tag1", "tag2"]'
        strategy.template_id = None
        strategy.latest_evaluation = None
        strategy.score = None
        strategy.created_at = "2024-01-01T00:00:00"
        strategy.updated_at = "2024-01-01T00:00:00"
        return strategy

    def test_get_by_id_found(self, mock_strategy):
        """Test get_by_id returns strategy when found"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_strategy

        result = repo.get_by_id(mock_db, "strategy-123", "user-1")

        assert result == mock_strategy

    def test_get_by_id_not_found(self):
        """Test get_by_id returns None when not found"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = None

        result = repo.get_by_id(mock_db, "nonexistent", "user-1")

        assert result is None

    def test_list_strategies_basic(self, mock_strategy):
        """Test list_strategies returns strategies"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.count.return_value = 1
        mock_query.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [mock_strategy]

        rows, total = repo.list_strategies(mock_db, "user-1")

        assert rows == [mock_strategy]
        assert total == 1

    def test_list_strategies_pagination(self, mock_strategy):
        """Test list_strategies pagination"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.count.return_value = 100
        mock_query.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [mock_strategy]

        rows, total = repo.list_strategies(mock_db, "user-1", limit=10, offset=20)

        # Verify offset and limit were used
        mock_query.order_by.return_value.offset.assert_called_with(20)

    def test_create_strategy(self):
        """Test create_strategy creates new strategy"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()

        result = repo.create_strategy(
            mock_db,
            "user-1",
            "New Strategy",
            "A new strategy",
            "code here",
            {"period": 14},
            "stock",
            ["tag1"],
            "template-1",
        )

        # Verify db.add was called
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

        assert result.user_id == "user-1"
        assert result.name == "New Strategy"

    def test_create_strategy_default_values(self):
        """Test create_strategy uses default values"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()

        result = repo.create_strategy(
            mock_db,
            "user-1",
            "Strategy",
        )

        assert result.description == ""
        assert result.code == ""
        assert result.asset_class == "stock"

    def test_update_strategy_name(self, mock_strategy):
        """Test update_strategy updates name"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()

        result = repo.update_strategy(mock_db, mock_strategy, name="Updated Name")
        _ = result  # for future assertion

        assert mock_strategy.name == "Updated Name"
        assert mock_strategy.updated_at is not None

    def test_update_strategy_ignores_none_values(self, mock_strategy):
        """Test update_strategy ignores None values"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        mock_db = MagicMock()

        original_name = mock_strategy.name
        repo.update_strategy(mock_db, mock_strategy, name=None)

        assert mock_strategy.name == original_name

    def test_serialize_strategy(self, mock_strategy):
        """Test serialize_strategy returns dict"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        repo = StrategyRepository()

        result = repo.serialize(mock_strategy)

        assert result["id"] == "strategy-123"
        assert result["user_id"] == "user-1"
        assert result["name"] == "Test Strategy"
        assert result["status"] == "draft"


class TestStrategyVersionRepository:
    """Test StrategyVersionRepository class"""

    @pytest.fixture
    def mock_version(self):
        """Create a mock StrategyVersion object"""
        version = MagicMock()
        version.id = "version-123"
        version.strategy_id = "strategy-123"
        version.version_name = "v1"
        version.code = "print('v1')"
        version.params = '{"period": 14}'
        version.summary = "Initial version"
        version.is_default = True
        version.created_at = "2024-01-01T00:00:00"
        return version

    def test_list_versions(self, mock_version):
        """Test list_versions returns versions"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value.limit.return_value.all.return_value = [mock_version]

        result = repo.list_versions(mock_db, "strategy-123")

        assert result == [mock_version]

    def test_get_by_id_found(self, mock_version):
        """Test get_by_id returns version when found"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_version

        result = repo.get_by_id(mock_db, "version-123", "strategy-123")

        assert result == mock_version

    def test_get_by_id_not_found(self):
        """Test get_by_id returns None when not found"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = None

        result = repo.get_by_id(mock_db, "nonexistent", "strategy-123")

        assert result is None

    def test_create_version_set_as_default(self):
        """Test create_version with set_as_default=True"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()

        result = repo.create_version(
            mock_db, "strategy-123", "v1", "print('v1')", {"period": 14}, "Initial version", set_as_default=True
        )

        # Verify update was called to clear existing defaults
        mock_db.query.return_value.filter.return_value.update.assert_called()
        mock_db.add.assert_called_once()

        assert result.version_name == "v1"
        assert result.is_default == 1

    def test_create_version_not_default(self):
        """Test create_version with set_as_default=False"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()

        result = repo.create_version(
            mock_db, "strategy-123", "v2", "print('v2')", {"period": 20}, "Second version", set_as_default=False
        )

        assert result.is_default == 0

    def test_delete_version_non_default(self, mock_version):
        """Test delete_version deletes non-default version"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()
        mock_version.is_default = False

        repo.delete_version(mock_db, mock_version)

        mock_db.delete.assert_called_once_with(mock_version)

    def test_delete_version_default_raises(self, mock_version):
        """Test delete_version raises for default version"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()
        mock_version.is_default = True

        with pytest.raises(ValueError, match="默认版本不可删除"):
            repo.delete_version(mock_db, mock_version)

    def test_set_default(self, mock_version):
        """Test set_default updates version"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()
        mock_db = MagicMock()

        repo.set_default(mock_db, mock_version)

        # Verify existing defaults were cleared
        mock_db.query.return_value.filter.return_value.update.assert_called()
        assert mock_version.is_default == 1

    def test_serialize_version(self, mock_version):
        """Test serialize_version returns dict"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()

        result = repo.serialize(mock_version)

        assert result["id"] == "version-123"
        assert result["strategy_id"] == "strategy-123"
        assert result["version_name"] == "v1"
        assert result["is_default"] is True

    def test_compare_versions(self):
        """Test compare_versions generates diff"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyVersionRepository

        repo = StrategyVersionRepository()

        v1 = MagicMock()
        v1.id = "v1-id"
        v1.version_name = "v1"
        v1.code = "line1\nline2\nline3"
        v1.params = '{"a": 1}'
        v1.is_default = True

        v2 = MagicMock()
        v2.id = "v2-id"
        v2.version_name = "v2"
        v2.code = "line1\nmodified\nline3"
        v2.params = '{"a": 2, "b": 3}'
        v2.is_default = False

        result = repo.compare_versions(v1, v2)

        assert "comparison_id" in result
        assert result["from_version"]["name"] == "v1"
        assert result["to_version"]["name"] == "v2"
        assert "code_diff" in result
        assert len(result["params_diff"]) > 0
        assert result["changed_lines"] > 0


class TestStrategyRepositorySingletons:
    """Test singleton functions"""

    def test_get_strategy_repository(self):
        """Test get_strategy_repository returns instance"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import get_strategy_repository

        repo = get_strategy_repository()
        assert repo is not None

    def test_get_strategy_version_repository(self):
        """Test get_strategy_version_repository returns instance"""
        from backend.src.apps.strategies.infrastructure.strategy_repository import get_strategy_version_repository

        repo = get_strategy_version_repository()
        assert repo is not None


class TestStrategyRepositoryRegistry:
    """统一策略注册表查询的筛选语义（2026-11-02）

    为什么用**真实 SQLite**而不是 mock db：``list_registry`` 的价值全在筛选语义
    （source → origin/owner_scope 的映射、category 精确匹配、keyword 的 ilike
    三列匹配、软删过滤）。用 mock db 只能断言「调用链跑过」，断言不出「筛选
    本身对不对」—— 而这正是本次把查询从 Service 下沉到仓储层时最该被钉住的部分。

    这里只建 ``quant_strategies`` 单表（``Strategy.__table__.create``），
    不碰 ``Base.metadata`` 全局注册表，也不会写到任何文件库（内存引擎）。
    """

    @pytest.fixture
    def registry_db(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        from backend.src.db.models.strategy import Strategy

        engine = create_engine("sqlite://")
        Strategy.__table__.create(engine)
        session = sessionmaker(bind=engine)()

        def _row(sid, name, **kwargs):
            return Strategy(
                id=sid,
                user_id=kwargs.get("user_id", "u-" + sid),
                name=name,
                description=kwargs.get("description", ""),
                category=kwargs.get("category", ""),
                origin=kwargs.get("origin", "user"),
                owner_scope=kwargs.get("owner_scope", "user"),
                tags=kwargs.get("tags", "[]"),
                created_at="2026-01-01T00:00:00",
                updated_at="2026-01-01T00:00:00",
                deleted_at=kwargs.get("deleted_at"),
            )

        session.add_all(
            [
                # 内置注册表来源（origin=builtin 且 owner_scope=system：
                # 它同时命中 source=builtin 与 source=library 两个筛选口径，
                # 但展示时归一为 builtin —— 见下方重叠语义用例）
                _row(
                    "a1",
                    "MA Crossover",
                    description="移动平均",
                    category="trend",
                    origin="builtin",
                    owner_scope="system",
                    tags='["ma"]',
                ),
                # 预置策略库来源
                _row("a2", "Grid", description="网格", category="grid", origin="library", owner_scope="system"),
                # 用户自建
                _row("a3", "我的 RSI", description="用户策略", category="trend", origin="user", owner_scope="user"),
                # 用户自建、分类为空（触发展示层的 category 兜底）
                _row("a5", "无分类策略", origin="user", owner_scope="user"),
                # 已软删（必须被过滤掉）
                _row("a4", "已删除策略", category="trend", deleted_at="2026-02-01T00:00:00"),
            ]
        )
        session.commit()
        yield session
        session.close()

    @pytest.fixture
    def repo(self):
        from backend.src.apps.strategies.infrastructure.strategy_repository import StrategyRepository

        return StrategyRepository()

    def _ids(self, rows):
        return [r.id for r in rows]

    def test_list_registry_excludes_soft_deleted(self, repo, registry_db):
        """软删策略不可见"""
        rows = repo.list_registry(registry_db)
        assert self._ids(rows) == ["a1", "a2", "a3", "a5"]

    def test_list_registry_filter_source_builtin(self, repo, registry_db):
        """source=builtin → origin=='builtin'"""
        rows = repo.list_registry(registry_db, source="builtin")
        assert self._ids(rows) == ["a1"]

    def test_list_registry_filter_source_library(self, repo, registry_db):
        """source=library → owner_scope=='system'

        ⚠️ 口径重叠（**既有行为，本次分层搬迁未改**）：a1 同时满足
        ``origin=='builtin'`` 与 ``owner_scope=='system'``，因此它既被
        source=builtin 命中，也被 source=library 命中；但展示层的 source 推导
        是「origin=builtin 优先」，会把它归为 builtin —— 即**筛选口径与展示口径
        不一致**，前端分栏计数可能重复计入。已在 docs/NEXT.md 记为待决项。
        """
        rows = repo.list_registry(registry_db, source="library")
        assert self._ids(rows) == ["a1", "a2"]

    def test_list_registry_filter_source_user(self, repo, registry_db):
        """source=user → owner_scope=='user'"""
        rows = repo.list_registry(registry_db, source="user")
        assert self._ids(rows) == ["a3", "a5"]

    def test_list_registry_filter_category(self, repo, registry_db):
        """category 精确匹配"""
        rows = repo.list_registry(registry_db, category="trend")
        assert self._ids(rows) == ["a1", "a3"]

    def test_list_registry_filter_keyword_matches_name_description_id(self, repo, registry_db):
        """keyword 同时匹配 name / description / id（ilike，大小写不敏感）"""
        assert self._ids(repo.list_registry(registry_db, keyword="crossover")) == ["a1"]
        assert self._ids(repo.list_registry(registry_db, keyword="移动")) == ["a1"]
        assert self._ids(repo.list_registry(registry_db, keyword="rsi")) == ["a3"]
        assert self._ids(repo.list_registry(registry_db, keyword="a2")) == ["a2"]

    def test_serialize_registry_normalizes_source(self, repo, registry_db):
        """注册表条目把 origin/owner_scope 归一为单一 source 维度"""
        by_id = {r.id: r for r in repo.list_registry(registry_db)}
        assert repo.serialize_registry(by_id["a1"])["source"] == "builtin"
        assert repo.serialize_registry(by_id["a2"])["source"] == "library"
        assert repo.serialize_registry(by_id["a3"])["source"] == "user"
        assert repo.serialize_registry(by_id["a5"])["source"] == "user"

    def test_serialize_registry_parses_tags_and_defaults(self, repo, registry_db):
        """tags 从 JSON 文本解析为数组（前端类型是 string[]）"""
        by_id = {r.id: r for r in repo.list_registry(registry_db)}
        assert repo.serialize_registry(by_id["a1"])["tags"] == ["ma"]
        assert repo.serialize_registry(by_id["a2"])["tags"] == []
        # 缺省 category 兜底为「趋势」（沿用历史行为）
        assert repo.serialize_registry(by_id["a5"])["category"] == "趋势"
