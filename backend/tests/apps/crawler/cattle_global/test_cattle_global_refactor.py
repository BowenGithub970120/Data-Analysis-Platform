"""Cattle Global 重构测试套件。

覆盖：
1. Python 导入测试 —— 确保所有模块能正常导入
2. DB_PATHS 验证 —— 验证 settings.DB_PATHS 包含 14 个 key，且路径存在
3. BaseCollector 接口测试 —— _source_db_path、_incremental_column、_build_incremental_where()
4. Collector 注册测试 —— 验证 14 个 collector 类都有 source_name 和 _TABLES
5. 增量逻辑单元测试 —— 验证 _build_incremental_where() 对不同 checkpoint 生成正确的 WHERE 子句
6. full_refresh 参数透传测试 —— 验证 API → Collector 链路参数一致性
7. 实体和值对象测试 —— 验证领域实体行为
"""

from __future__ import annotations

import asyncio
import sys
import unittest.mock as mock
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

import pytest

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 1: Python 导入测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestImports:
    """验证所有 cattle_global 模块可正常导入。"""

    def test_import_value_objects(self):
        """value_objects 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
            FetchStatus,
        )
        assert DataSourceType.API == "api"
        assert DataSourceType.CSV_DOWNLOAD == "csv_download"
        assert FetchStatus.PENDING == "pending"
        assert FetchStatus.COMPLETED == "completed"

    def test_import_entities(self):
        """entities 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import (
            DataSource,
            FetchTask,
            CrawlCheckpoint,
            FetchResult,
        )
        assert DataSource is not None
        assert FetchTask is not None
        assert CrawlCheckpoint is not None
        assert FetchResult is not None

    def test_import_repositories(self):
        """repositories (ABC) 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.domain.repositories import (
            DataSourceRepository,
            FetchTaskRepository,
            CrawlCheckpointRepository,
            DataQueryRepository,
        )
        assert DataSourceRepository is not None
        assert FetchTaskRepository is not None
        assert CrawlCheckpointRepository is not None
        assert DataQueryRepository is not None

    def test_import_commands(self):
        """commands 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchSourceCommand,
            FetchAllCommand,
            StopSourceCommand,
        )
        assert FetchSourceCommand is not None
        assert FetchAllCommand is not None
        assert StopSourceCommand is not None

    def test_import_queries(self):
        """queries 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.application.queries import (
            GetSourceStatusQuery,
            GetAllStatusQuery,
            QueryDataQuery,
            GetTableSchemaQuery,
            ListTablesQuery,
            GetStatsQuery,
        )
        assert GetSourceStatusQuery is not None
        assert GetAllStatusQuery is not None
        assert QueryDataQuery is not None

    def test_import_handlers(self):
        """handlers 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.application.handlers import (
            FetchSourceHandler,
            FetchAllHandler,
            GetSourceStatusHandler,
            GetAllStatusHandler,
            QueryDataHandler,
            StopSourceHandler,
        )
        assert FetchSourceHandler is not None
        assert FetchAllHandler is not None
        assert StopSourceHandler is not None

    def test_import_base_collector(self):
        """base_collector 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
            _infer_sqlite_type,
        )
        assert BaseCollector is not None
        assert _infer_sqlite_type is not None

    def test_import_collectors_package(self):
        """collectors 包可导入，且 COLLECTOR_REGISTRY 存在。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
            COLLECTOR_REGISTRY,
            ArgentinaCollector,
            BrazilCollector,
            USACollector,
            AustraliaCollector,
            CanadaCollector,
            EuropeCollector,
            NewZealandCollector,
            UruguayCollector,
            ClimateCollector,
            ComtradeCollector,
            FAOCollector,
            MLACollector,
            OECDCollector,
            OWIDCollector,
        )
        assert COLLECTOR_REGISTRY is not None
        assert len(COLLECTOR_REGISTRY) == 14

    def test_import_repositories_impl(self):
        """repositories 实现层可导入。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
            SqlDataSourceRepository,
            SqlFetchTaskRepository,
            SqlCrawlCheckpointRepository,
            SqlDataQueryRepository,
        )
        assert SqlDataSourceRepository is not None
        assert SqlFetchTaskRepository is not None
        assert SqlCrawlCheckpointRepository is not None
        assert SqlDataQueryRepository is not None

    def test_import_services(self):
        """services 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.domain.services import (
            CattleGlobalDomainService,
        )
        assert CattleGlobalDomainService is not None

    def test_import_schemas(self):
        """schemas 模块可导入。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            FetchSourceRequest,
            FetchAllRequest,
            FetchSourceResponse,
            FetchAllResponse,
            SourceStatusResponse,
            AllStatusResponse,
        )
        assert FetchSourceRequest is not None
        assert FetchAllRequest is not None

    def test_import_checkpoint_orm(self):
        """checkpoint ORM 可导入。"""
        from backend.db.models.cattle_global.checkpoint import CrawlCheckpointORM
        assert CrawlCheckpointORM is not None
        assert CrawlCheckpointORM.__tablename__ == "crawl_checkpoint"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 2: DB_PATHS 验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDBPaths:
    """验证 settings.DB_PATHS 配置正确。"""

    EXPECTED_KEYS = [
        "argentina", "brazil", "usa", "australia", "canada",
        "europe", "new_zealand", "uruguay", "climate", "comtrade",
        "fao", "mla", "oecd", "owid",
    ]

    def test_db_paths_has_14_keys(self):
        """DB_PATHS 应包含 14 个 key。"""
        from backend.core.config import settings
        db_paths = settings.DB_PATHS
        assert len(db_paths) == 14, f"Expected 14 keys, got {len(db_paths)}"

    def test_db_paths_contains_all_expected_keys(self):
        """DB_PATHS 应包含所有 14 个预期 key。"""
        from backend.core.config import settings
        db_paths = settings.DB_PATHS
        for key in self.EXPECTED_KEYS:
            assert key in db_paths, f"Missing key: {key}"

    def test_db_paths_values_are_path_objects(self):
        """DB_PATHS 的值应为 Path 对象。"""
        from backend.core.config import settings
        for key, value in settings.DB_PATHS.items():
            assert isinstance(value, Path), (
                f"DB_PATHS['{key}'] is {type(value).__name__}, expected Path"
            )

    def test_db_paths_keys_match_collector_registry(self):
        """DB_PATHS 的 key 应与 COLLECTOR_REGISTRY 的 key 一致。"""
        from backend.core.config import settings
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
            COLLECTOR_REGISTRY,
        )
        db_keys = set(settings.DB_PATHS.keys())
        registry_keys = set(COLLECTOR_REGISTRY.keys())
        assert db_keys == registry_keys, (
            f"DB_PATHS keys differ from COLLECTOR_REGISTRY keys.\n"
            f"Only in DB_PATHS: {db_keys - registry_keys}\n"
            f"Only in REGISTRY: {registry_keys - db_keys}"
        )

    def test_individual_db_path_properties_exist(self):
        """验证 14 个单独的 DB_PATH_XXX 属性存在。"""
        from backend.core.config import settings
        expected_attrs = [
            "DB_PATH_ARGENTINA", "DB_PATH_BRAZIL", "DB_PATH_USA",
            "DB_PATH_AUSTRALIA", "DB_PATH_CANADA", "DB_PATH_EUROPE",
            "DB_PATH_NEW_ZEALAND", "DB_PATH_URUGUAY", "DB_PATH_CLIMATE",
            "DB_PATH_COMTRADE", "DB_PATH_FAO", "DB_PATH_MLA",
            "DB_PATH_OECD", "DB_PATH_OWID",
        ]
        for attr in expected_attrs:
            assert hasattr(settings, attr), f"Missing attribute: {attr}"
            val = getattr(settings, attr)
            assert isinstance(val, Path), (
                f"{attr} is {type(val).__name__}, expected Path"
            )

    def test_db_paths_consistency_with_individual_properties(self):
        """DB_PATHS 值与单独的 DB_PATH_XXX 属性一致。"""
        from backend.core.config import settings
        for key, val in settings.DB_PATHS.items():
            attr_name = f"DB_PATH_{key.upper()}"
            individual_val = getattr(settings, attr_name)
            assert val == individual_val, (
                f"DB_PATHS['{key}']={val} != {attr_name}={individual_val}"
            )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 3: BaseCollector 接口测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestBaseCollectorInterface:
    """验证 BaseCollector 的核心接口行为。"""

    @pytest.fixture
    def mock_session(self):
        """创建 mock SQLAlchemy Session。"""
        return MagicMock()

    @pytest.fixture
    def base_collector(self, mock_session):
        """创建 BaseCollector 实例用于测试。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        class TestCollector(BaseCollector):
            source_name = "argentina"
            source_type = DataSourceType.CSV_DOWNLOAD
            _TABLES = ["test_table"]

        return TestCollector(mock_session)

    def test_source_db_path_resolves_correctly(self, base_collector, monkeypatch):
        """_source_db_path 应从 settings.DB_PATHS 正确解析。"""
        from pathlib import Path

        fake_path = Path("/fake/path/to/argentina.db")

        # Patch the settings reference inside the base_collector module
        # (since it imports `from backend.core.config import settings` at module level)
        monkeypatch.setattr(
            "backend.src.apps.crawler.cattle_global.infrastructure.base_collector.settings",
            MagicMock(DB_PATHS={"argentina": fake_path}),
        )

        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        class TestCollector(BaseCollector):
            source_name = "argentina"
            source_type = DataSourceType.CSV_DOWNLOAD
            _TABLES = ["test_table"]

        collector = TestCollector(MagicMock())
        assert collector._source_db_path == str(fake_path)

    def test_source_db_path_raises_for_unknown_source(self):
        """_source_db_path 对未注册 source_name 应抛出 ValueError。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        class UnknownCollector(BaseCollector):
            source_name = "nonexistent_source"
            source_type = DataSourceType.API
            _TABLES = []

        collector = UnknownCollector(MagicMock())
        with pytest.raises(ValueError, match="not found in settings.DB_PATHS"):
            _ = collector._source_db_path

    def test_default_incremental_column_is_date(self, base_collector):
        """默认 _incremental_column 应为 "date"。"""
        assert base_collector._incremental_column == "date"

    def test_incremental_column_can_be_overridden(self):
        """子类应能覆盖 _incremental_column。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        class RowidCollector(BaseCollector):
            source_name = "argentina"
            source_type = DataSourceType.CSV_DOWNLOAD
            _TABLES = ["test"]

            @property
            def _incremental_column(self) -> str:
                return "rowid"

        collector = RowidCollector(MagicMock())
        assert collector._incremental_column == "rowid"

    def test_full_table_name(self, base_collector):
        """_full_table() 应返回 {source}_{table} 格式。"""
        assert base_collector._full_table("senasa") == "argentina_senasa"

    def test_compute_row_hash_is_deterministic(self, base_collector):
        """_compute_row_hash 对相同输入应返回相同 hash。"""
        row = {"col1": "a", "col2": 1}
        h1 = base_collector._compute_row_hash(row)
        h2 = base_collector._compute_row_hash(row)
        assert h1 == h2
        assert len(h1) == 32  # MD5 hex digest length

    def test_compute_row_hash_differs_for_different_input(self, base_collector):
        """_compute_row_hash 对不同输入应返回不同 hash。"""
        h1 = base_collector._compute_row_hash({"col1": "a"})
        h2 = base_collector._compute_row_hash({"col1": "b"})
        assert h1 != h2

    def test_compute_row_hash_order_independent(self, base_collector):
        """_compute_row_hash 应对不同 key 顺序返回相同 hash（sort_keys=True）。"""
        h1 = base_collector._compute_row_hash({"a": 1, "b": 2})
        h2 = base_collector._compute_row_hash({"b": 2, "a": 1})
        assert h1 == h2


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 4: Collector 注册测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCollectorRegistry:
    """验证 14 个 collector 类正确注册。"""

    EXPECTED_COLLECTORS = {
        "argentina": "ArgentinaCollector",
        "brazil": "BrazilCollector",
        "usa": "USACollector",
        "australia": "AustraliaCollector",
        "canada": "CanadaCollector",
        "europe": "EuropeCollector",
        "new_zealand": "NewZealandCollector",
        "uruguay": "UruguayCollector",
        "climate": "ClimateCollector",
        "comtrade": "ComtradeCollector",
        "fao": "FAOCollector",
        "mla": "MLACollector",
        "oecd": "OECDCollector",
        "owid": "OWIDCollector",
    }

    @pytest.fixture
    def registry(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
            COLLECTOR_REGISTRY,
        )
        return COLLECTOR_REGISTRY

    def test_registry_has_14_entries(self, registry):
        """COLLECTOR_REGISTRY 应有 14 个条目。"""
        assert len(registry) == 14, f"Expected 14, got {len(registry)}"

    def test_registry_contains_all_expected_keys(self, registry):
        """COLLECTOR_REGISTRY 应包含所有 14 个 key。"""
        for key in self.EXPECTED_COLLECTORS:
            assert key in registry, f"Missing collector: {key}"

    def test_registry_values_are_classes(self, registry):
        """COLLECTOR_REGISTRY 的值应为类。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        for key, cls in registry.items():
            assert isinstance(cls, type), (
                f"COLLECTOR_REGISTRY['{key}'] is not a class: {type(cls)}"
            )
            assert issubclass(cls, BaseCollector), (
                f"COLLECTOR_REGISTRY['{key}'] is not a BaseCollector subclass"
            )

    def test_each_collector_has_source_name(self, registry):
        """每个 collector 类应有 source_name。"""
        for key, cls in registry.items():
            assert cls.source_name != "", (
                f"{cls.__name__}.source_name is empty"
            )
            assert cls.source_name == key, (
                f"{cls.__name__}.source_name='{cls.source_name}' != registry key='{key}'"
            )

    def test_each_collector_has_source_type(self, registry):
        """每个 collector 类应有 source_type。"""
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )
        for key, cls in registry.items():
            assert isinstance(cls.source_type, DataSourceType), (
                f"{cls.__name__}.source_type is not DataSourceType"
            )

    def test_each_collector_has_non_empty_tables(self, registry):
        """每个 collector 类应有非空的 _TABLES 列表。"""
        for key, cls in registry.items():
            assert len(cls._TABLES) > 0, (
                f"{cls.__name__}._TABLES is empty"
            )
            assert all(isinstance(t, str) for t in cls._TABLES), (
                f"{cls.__name__}._TABLES contains non-string entries"
            )

    def test_collectors_do_not_have_collect_single_table_method(self, registry):
        """重构后，子类不应有 _collect_single_table() 方法（已提取到基类）。"""
        for key, cls in registry.items():
            # 检查 _collect_single_table 是否定义在子类自身（非继承自基类）
            has_own = "_collect_single_table" in cls.__dict__
            assert not has_own, (
                f"{cls.__name__} still defines _collect_single_table() — "
                f"should be removed (logic extracted to BaseCollector)"
            )

    def test_registry_export_matches(self, registry):
        """COLLECTOR_REGISTRY 与 __all__ 导出列表一致。"""
        from backend.src.apps.crawler.cattle_global.infrastructure import collectors as pkg
        exported = set(pkg.__all__) - {"COLLECTOR_REGISTRY"}
        registered_names = {cls.__name__ for cls in registry.values()}
        assert exported == registered_names, (
            f"__all__ mismatch:\nOnly in __all__: {exported - registered_names}\n"
            f"Only in registry: {registered_names - exported}"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 5: 增量逻辑单元测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestIncrementalLogic:
    """验证 _build_incremental_where() 的增量逻辑。"""

    @pytest.fixture
    def collector(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        class TestCollector(BaseCollector):
            source_name = "argentina"
            source_type = DataSourceType.CSV_DOWNLOAD
            _TABLES = ["test"]

        return TestCollector(MagicMock())

    def test_none_checkpoint_returns_empty_where(self, collector):
        """checkpoint=None → 全量查询，WHERE 子句为空。"""
        clause, params = collector._build_incremental_where(None)
        assert clause == ""
        assert params == {}

    def test_checkpoint_with_none_last_key_returns_empty_where(self, collector):
        """checkpoint.last_key=None → 全量查询。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint
        cp = CrawlCheckpoint(
            source_name="argentina",
            table_name="test",
            last_key=None,
        )
        clause, params = collector._build_incremental_where(cp)
        assert clause == ""
        assert params == {}

    def test_checkpoint_with_last_key_generates_where(self, collector):
        """checkpoint.last_key 有值时，生成正确的 WHERE 子句。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint
        cp = CrawlCheckpoint(
            source_name="argentina",
            table_name="test",
            last_key="2024-01-15",
            incremental_column="date",
        )
        clause, params = collector._build_incremental_where(cp)
        assert '"date" > :_inc_key' in clause
        assert params == {"_inc_key": "2024-01-15"}

    def test_incremental_column_from_checkpoint_used(self, collector):
        """checkpoint 中的 incremental_column 优先于默认值。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint
        cp = CrawlCheckpoint(
            source_name="argentina",
            table_name="test",
            last_key="5000",
            incremental_column="rowid",
        )
        clause, params = collector._build_incremental_where(cp)
        assert '"rowid" > :_inc_key' in clause
        assert params == {"_inc_key": "5000"}

    def test_default_incremental_column_when_checkpoint_has_none(self, collector):
        """checkpoint.incremental_column 为空时使用默认 "date"。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint
        cp = CrawlCheckpoint(
            source_name="argentina",
            table_name="test",
            last_key="2024-06-01",
            incremental_column="",
        )
        clause, params = collector._build_incremental_where(cp)
        assert '"date" > :_inc_key' in clause

    def test_where_clause_uses_double_quotes(self, collector):
        """WHERE 子句中的列名应使用双引号包裹（SQLite 兼容）。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint
        cp = CrawlCheckpoint(
            source_name="argentina",
            table_name="test",
            last_key="2024-01-01",
            incremental_column="date",
        )
        clause, params = collector._build_incremental_where(cp)
        assert clause.startswith('WHERE "')
        assert '" > :_inc_key' in clause

    def test_single_dimension_incremental_only(self, collector):
        """验证增量 WHERE 只使用单一维度（不包含 OR rowid > ?）。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint
        cp = CrawlCheckpoint(
            source_name="argentina",
            table_name="test",
            last_key="2024-01-01",
            incremental_column="date",
        )
        clause, params = collector._build_incremental_where(cp)
        # 不应包含 OR rowid（旧逻辑）
        assert "OR" not in clause.upper()
        assert "rowid" not in clause.lower()
        # 应为单一条件
        assert clause.count(">") == 1


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 6: full_refresh 参数透传测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFullRefreshPassthrough:
    """验证 full_refresh 参数从 API 到 Collector 的全链路透传。"""

    def test_fetch_source_command_full_refresh_default(self):
        """FetchSourceCommand.full_refresh 默认为 False。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchSourceCommand,
        )
        cmd = FetchSourceCommand(source_name="argentina")
        assert cmd.full_refresh is False

    def test_fetch_source_command_full_refresh_true(self):
        """FetchSourceCommand 可以设置 full_refresh=True。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchSourceCommand,
        )
        cmd = FetchSourceCommand(source_name="argentina", full_refresh=True)
        assert cmd.full_refresh is True

    def test_fetch_all_command_full_refresh_default(self):
        """FetchAllCommand.full_refresh 默认为 False。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchAllCommand,
        )
        cmd = FetchAllCommand(source_names=["argentina", "brazil"])
        assert cmd.full_refresh is False

    def test_fetch_all_command_full_refresh_true(self):
        """FetchAllCommand 可以设置 full_refresh=True。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchAllCommand,
        )
        cmd = FetchAllCommand(source_names=["argentina"], full_refresh=True)
        assert cmd.full_refresh is True

    def test_fetch_source_request_full_refresh_field(self):
        """FetchSourceRequest schema 有 fullRefresh 字段，默认 False。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            FetchSourceRequest,
        )
        req = FetchSourceRequest(sourceName="argentina")
        assert req.fullRefresh is False

    def test_fetch_all_request_full_refresh_field(self):
        """FetchAllRequest schema 有 fullRefresh 字段，默认 False。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            FetchAllRequest,
        )
        req = FetchAllRequest(sourceNames=["argentina"])
        assert req.fullRefresh is False

    def test_collect_passes_full_refresh_to_collect_table(self):
        """collect() 应将 full_refresh 参数传递给 _collect_table()。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        mock_result = MagicMock()
        mock_result.rows_inserted = 10
        mock_result.rows_skipped = 0
        mock_result.rows_errors = 0
        mock_result.duration_seconds = 0.1
        mock_result.success = True

        class SpyCollector(BaseCollector):
            source_name = "test"
            source_type = DataSourceType.API
            _TABLES = ["table_a", "table_b"]

            async def _collect_table(self, table_name, *, full_refresh=False, stop_event=None):
                self._last_full_refresh = full_refresh
                return mock_result

        collector = SpyCollector(MagicMock())
        asyncio.run(collector.collect(full_refresh=True))

        assert collector._last_full_refresh is True

    def test_collect_passes_full_refresh_false_by_default(self):
        """collect() 默认 full_refresh=False。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        mock_result = MagicMock()
        mock_result.rows_inserted = 5
        mock_result.rows_skipped = 0
        mock_result.rows_errors = 0
        mock_result.duration_seconds = 0.1
        mock_result.success = True

        class SpyCollector(BaseCollector):
            source_name = "test"
            source_type = DataSourceType.API
            _TABLES = ["table_a"]

            async def _collect_table(self, table_name, *, full_refresh=False, stop_event=None):
                self._last_full_refresh = full_refresh
                return mock_result

        collector = SpyCollector(MagicMock())
        asyncio.run(collector.collect())

        assert collector._last_full_refresh is False

    def test_collect_single_table_with_full_refresh(self):
        """collect(table_name='specific') 应传递 full_refresh。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            BaseCollector,
        )
        from backend.src.apps.crawler.cattle_global.domain.value_objects import (
            DataSourceType,
        )

        mock_result = MagicMock()
        mock_result.rows_inserted = 3
        mock_result.rows_skipped = 0
        mock_result.rows_errors = 0
        mock_result.duration_seconds = 0.1
        mock_result.success = True

        class SpyCollector(BaseCollector):
            source_name = "test"
            source_type = DataSourceType.API
            _TABLES = ["table_a", "table_b"]

            async def _collect_table(self, table_name, *, full_refresh=False, stop_event=None):
                self._last_table = table_name
                self._last_full_refresh = full_refresh
                return mock_result

        collector = SpyCollector(MagicMock())
        asyncio.run(collector.collect(table_name="table_x", full_refresh=True))

        assert collector._last_table == "table_x"
        assert collector._last_full_refresh is True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 7: 实体和值对象测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDomainEntities:
    """验证领域实体的核心行为。"""

    def test_data_source_creation(self):
        """DataSource 实体创建。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import DataSource
        from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType

        ds = DataSource(
            name="argentina",
            country="Argentina",
            source_type=DataSourceType.CSV_DOWNLOAD,
        )
        assert ds.name == "argentina"
        assert ds.enabled is True
        assert ds.last_fetched is None

    def test_data_source_disable_enable(self):
        """DataSource 启用/禁用切换。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import DataSource
        from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType

        ds = DataSource(
            name="brazil",
            country="Brazil",
            source_type=DataSourceType.CSV_DOWNLOAD,
        )
        ds.disable()
        assert ds.enabled is False
        ds.enable()
        assert ds.enabled is True

    def test_data_source_mark_fetched(self):
        """DataSource.mark_fetched 更新最后采集时间。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import DataSource
        from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType

        ds = DataSource(
            name="usa",
            country="United States",
            source_type=DataSourceType.API,
        )
        assert ds.last_fetched is None
        ds.mark_fetched(table_count=5)
        assert ds.last_fetched is not None
        assert ds.table_count == 5

    def test_fetch_task_lifecycle(self):
        """FetchTask 状态流转：PENDING → RUNNING → COMPLETED。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchTask

        task = FetchTask(task_id="test:abc", source_name="test")
        assert task.status.value == "pending"
        assert task.started_at is None

        task.start()
        assert task.status.value == "running"
        assert task.started_at is not None

        task.complete(rows_fetched=100)
        assert task.status.value == "completed"
        assert task.completed_at is not None
        assert task.rows_fetched == 100

    def test_fetch_task_fail(self):
        """FetchTask 失败状态。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchTask

        task = FetchTask(task_id="test:def", source_name="test")
        task.start()
        task.fail("Connection timeout")
        assert task.status.value == "failed"
        assert task.error_message == "Connection timeout"

    def test_crawl_checkpoint_default_incremental_column(self):
        """CrawlCheckpoint 默认 incremental_column 为 "date"。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint

        cp = CrawlCheckpoint(source_name="test", table_name="tbl")
        assert cp.incremental_column == "date"

    def test_crawl_checkpoint_custom_incremental_column(self):
        """CrawlCheckpoint 支持自定义 incremental_column。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint

        cp = CrawlCheckpoint(
            source_name="test",
            table_name="tbl",
            incremental_column="rowid",
        )
        assert cp.incremental_column == "rowid"

    def test_crawl_checkpoint_update(self):
        """CrawlCheckpoint.update 更新位置。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint

        cp = CrawlCheckpoint(source_name="test", table_name="tbl", total_rows=10)
        cp.update(last_key="2024-06-01", rows_added=5)
        assert cp.last_key == "2024-06-01"
        assert cp.total_rows == 15
        assert cp.last_fetched is not None

    def test_fetch_result_rows_total(self):
        """FetchResult.rows_total 计算正确。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult

        result = FetchResult(
            source_name="test",
            table_name="tbl",
            rows_inserted=100,
            rows_skipped=20,
            rows_errors=3,
        )
        assert result.rows_total == 123

    def test_fetch_result_bool(self):
        """FetchResult.__bool__ 基于 success 字段。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult

        good = FetchResult(source_name="test", table_name="tbl", success=True)
        bad = FetchResult(source_name="test", table_name="tbl", success=False)
        assert bool(good) is True
        assert bool(bad) is False

    def test_fetch_result_defaults(self):
        """FetchResult 默认值。"""
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult

        result = FetchResult(source_name="test", table_name="tbl")
        assert result.rows_inserted == 0
        assert result.rows_skipped == 0
        assert result.rows_errors == 0
        assert result.duration_seconds == 0.0
        assert result.success is True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 8: CQRS 命令不可变性测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCommandsImmutability:
    """验证命令对象是不可变的（frozen dataclass）。"""

    def test_fetch_source_command_is_frozen(self):
        """FetchSourceCommand 应为 frozen dataclass。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchSourceCommand,
        )
        cmd = FetchSourceCommand(source_name="argentina")
        with pytest.raises(Exception):
            cmd.source_name = "brazil"  # type: ignore[misc]

    def test_fetch_all_command_is_frozen(self):
        """FetchAllCommand 应为 frozen dataclass。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchAllCommand,
        )
        cmd = FetchAllCommand(source_names=["argentina"])
        with pytest.raises(Exception):
            cmd.source_names = ["brazil"]  # type: ignore[misc]

    def test_stop_source_command_is_frozen(self):
        """StopSourceCommand 应为 frozen dataclass。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            StopSourceCommand,
        )
        cmd = StopSourceCommand(source_name="argentina")
        with pytest.raises(Exception):
            cmd.source_name = "brazil"  # type: ignore[misc]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 9: _infer_sqlite_type 工具函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInferSqliteType:
    """验证 _infer_sqlite_type 类型推断正确。"""

    def test_none_infers_text(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            _infer_sqlite_type,
        )
        assert _infer_sqlite_type(None) == "TEXT"

    def test_bool_infers_integer(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            _infer_sqlite_type,
        )
        assert _infer_sqlite_type(True) == "INTEGER"
        assert _infer_sqlite_type(False) == "INTEGER"

    def test_int_infers_integer(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            _infer_sqlite_type,
        )
        assert _infer_sqlite_type(42) == "INTEGER"
        assert _infer_sqlite_type(-1) == "INTEGER"
        assert _infer_sqlite_type(0) == "INTEGER"

    def test_float_infers_real(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            _infer_sqlite_type,
        )
        assert _infer_sqlite_type(3.14) == "REAL"
        assert _infer_sqlite_type(0.0) == "REAL"

    def test_bytes_infers_blob(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            _infer_sqlite_type,
        )
        assert _infer_sqlite_type(b"hello") == "BLOB"
        assert _infer_sqlite_type(bytearray(b"world")) == "BLOB"

    def test_str_infers_text(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            _infer_sqlite_type,
        )
        assert _infer_sqlite_type("hello") == "TEXT"
        assert _infer_sqlite_type("") == "TEXT"

    def test_other_infers_text(self):
        from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
            _infer_sqlite_type,
        )
        assert _infer_sqlite_type([1, 2, 3]) == "TEXT"
        assert _infer_sqlite_type({"key": "val"}) == "TEXT"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 10: CrawlCheckpointORM 模型
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlCheckpointORM:
    """验证 CrawlCheckpointORM 模型定义。"""

    def test_tablename(self):
        """ORM 表名应为 crawl_checkpoint。"""
        from backend.db.models.cattle_global.checkpoint import CrawlCheckpointORM
        assert CrawlCheckpointORM.__tablename__ == "crawl_checkpoint"

    def test_incremental_column_field_exists(self):
        """ORM 应有 incremental_column 字段，默认值为 "date"。"""
        from backend.db.models.cattle_global.checkpoint import CrawlCheckpointORM
        from sqlalchemy import inspect

        mapper = inspect(CrawlCheckpointORM)
        columns = {c.name: c for c in mapper.columns}
        assert "incremental_column" in columns, (
            "incremental_column column missing from CrawlCheckpointORM"
        )
        col = columns["incremental_column"]
        assert col.default is not None or col.server_default is not None, (
            "incremental_column should have a default value"
        )

    def test_all_required_columns_exist(self):
        """验证 ORM 包含所有预期列。"""
        from backend.db.models.cattle_global.checkpoint import CrawlCheckpointORM
        from sqlalchemy import inspect

        expected = {
            "id", "source_name", "table_name", "last_key",
            "last_fetched", "total_rows", "extra_state", "incremental_column",
        }
        mapper = inspect(CrawlCheckpointORM)
        actual = {c.name for c in mapper.columns}
        missing = expected - actual
        assert not missing, f"Missing columns: {missing}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 11: Schemas (Pydantic DTOs)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSchemas:
    """验证 API Schemas 定义。"""

    def test_fetch_source_request_camelcase(self):
        """FetchSourceRequest 使用 camelCase 字段名。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            FetchSourceRequest,
        )
        req = FetchSourceRequest(sourceName="argentina", fullRefresh=True)
        assert req.sourceName == "argentina"
        assert req.fullRefresh is True

    def test_fetch_all_request_defaults(self):
        """FetchAllRequest 默认值。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            FetchAllRequest,
        )
        req = FetchAllRequest()
        assert req.sourceNames == []
        assert req.fullRefresh is False

    def test_fetch_source_response_structure(self):
        """FetchSourceResponse 结构验证。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            FetchSourceResponse,
        )
        resp = FetchSourceResponse(
            success=True,
            taskId="argentina:abc123",
            sourceName="argentina",
            status="completed",
            rowsFetched=50,
        )
        assert resp.success is True
        assert resp.taskId == "argentina:abc123"
        assert resp.rowsFetched == 50

    def test_fetch_all_response_structure(self):
        """FetchAllResponse 结构验证。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            FetchAllResponse,
            FetchTaskItem,
        )
        resp = FetchAllResponse(
            success=True,
            total=2,
            succeeded=2,
            failed=0,
            tasks=[
                FetchTaskItem(sourceName="argentina", status="completed", rowsFetched=50),
                FetchTaskItem(sourceName="brazil", status="completed", rowsFetched=30),
            ],
        )
        assert resp.total == 2
        assert len(resp.tasks) == 2
        assert resp.tasks[0].sourceName == "argentina"

    def test_stop_source_response(self):
        """StopSourceResponse 结构验证。"""
        from backend.src.apps.crawler.cattle_global.api.schemas import (
            StopSourceResponse,
        )
        resp = StopSourceResponse(success=True, message="Stop signal sent")
        assert resp.success is True
        assert "Stop" in resp.message


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 12: _SOURCE_META 完整性
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSourceMeta:
    """验证 _SOURCE_META 与 COLLECTOR_REGISTRY 一致。"""

    def test_source_meta_has_14_entries(self):
        """_SOURCE_META 应有 14 个数据源。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
            _SOURCE_META,
        )
        assert len(_SOURCE_META) == 14

    def test_source_meta_keys_match_registry(self):
        """_SOURCE_META keys 与 COLLECTOR_REGISTRY keys 一致。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
            _SOURCE_META,
        )
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
            COLLECTOR_REGISTRY,
        )
        assert set(_SOURCE_META.keys()) == set(COLLECTOR_REGISTRY.keys())

    def test_source_meta_entries_have_required_fields(self):
        """每个 _SOURCE_META 条目应有 country, source_type, source_dir。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
            _SOURCE_META,
        )
        for key, meta in _SOURCE_META.items():
            assert "country" in meta, f"{key}: missing country"
            assert "source_type" in meta, f"{key}: missing source_type"
            assert "source_dir" in meta, f"{key}: missing source_dir"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 13: Handler 单元测试（mock service）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestHandlers:
    """验证 Handler 的请求-响应编排。"""

    @pytest.fixture
    def mock_service(self):
        """创建 mock CattleGlobalDomainService。"""
        service = AsyncMock()
        return service

    def test_fetch_source_handler_passes_full_refresh(self, mock_service):
        """FetchSourceHandler 应将 full_refresh 传递给 service。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchSourceCommand,
        )
        from backend.src.apps.crawler.cattle_global.application.handlers import (
            FetchSourceHandler,
        )
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchTask
        from backend.src.apps.crawler.cattle_global.domain.value_objects import FetchStatus

        task = FetchTask(task_id="x:1", source_name="argentina")
        task.status = FetchStatus.COMPLETED
        task.rows_fetched = 100
        mock_service.fetch_source.return_value = task

        handler = FetchSourceHandler(mock_service)
        result = asyncio.run(
            handler.handle(FetchSourceCommand(source_name="argentina", full_refresh=True))
        )

        mock_service.fetch_source.assert_called_once_with(
            "argentina", full_refresh=True
        )
        assert result["success"] is True
        assert result["rows_fetched"] == 100

    def test_fetch_source_handler_full_refresh_false(self, mock_service):
        """默认 full_refresh=False。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchSourceCommand,
        )
        from backend.src.apps.crawler.cattle_global.application.handlers import (
            FetchSourceHandler,
        )
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchTask
        from backend.src.apps.crawler.cattle_global.domain.value_objects import FetchStatus

        task = FetchTask(task_id="x:1", source_name="argentina")
        task.status = FetchStatus.COMPLETED
        mock_service.fetch_source.return_value = task

        handler = FetchSourceHandler(mock_service)
        asyncio.run(
            handler.handle(FetchSourceCommand(source_name="argentina"))
        )

        mock_service.fetch_source.assert_called_once_with(
            "argentina", full_refresh=False
        )

    def test_fetch_source_handler_value_error(self, mock_service):
        """ValueError 应被捕获并返回 error。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchSourceCommand,
        )
        from backend.src.apps.crawler.cattle_global.application.handlers import (
            FetchSourceHandler,
        )

        mock_service.fetch_source.side_effect = ValueError("Unknown source")
        handler = FetchSourceHandler(mock_service)
        result = asyncio.run(
            handler.handle(FetchSourceCommand(source_name="unknown"))
        )

        assert result["success"] is False
        assert "Unknown source" in result["error"]

    def test_fetch_all_handler_passes_full_refresh(self, mock_service):
        """FetchAllHandler 应将 full_refresh 传递给 service。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            FetchAllCommand,
        )
        from backend.src.apps.crawler.cattle_global.application.handlers import (
            FetchAllHandler,
        )
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchTask
        from backend.src.apps.crawler.cattle_global.domain.value_objects import FetchStatus

        task = FetchTask(task_id="x:1", source_name="argentina")
        task.status = FetchStatus.COMPLETED
        task.rows_fetched = 50
        mock_service.fetch_all.return_value = {"argentina": task}

        handler = FetchAllHandler(mock_service)
        result = asyncio.run(
            handler.handle(FetchAllCommand(
                source_names=["argentina"], full_refresh=True
            ))
        )

        mock_service.fetch_all.assert_called_once_with(
            source_names=["argentina"], full_refresh=True
        )
        assert result["total"] == 1
        assert result["succeeded"] == 1

    def test_stop_source_handler(self, mock_service):
        """StopSourceHandler 调用 service.stop_source。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            StopSourceCommand,
        )
        from backend.src.apps.crawler.cattle_global.application.handlers import (
            StopSourceHandler,
        )

        mock_service.stop_source.return_value = True
        handler = StopSourceHandler(mock_service)
        result = asyncio.run(
            handler.handle(StopSourceCommand(source_name="argentina"))
        )

        assert result["success"] is True
        assert "argentina" in result["message"]

    def test_stop_source_handler_not_running(self, mock_service):
        """未运行的 source 停止返回 False。"""
        from backend.src.apps.crawler.cattle_global.application.commands import (
            StopSourceCommand,
        )
        from backend.src.apps.crawler.cattle_global.application.handlers import (
            StopSourceHandler,
        )

        mock_service.stop_source.return_value = False
        handler = StopSourceHandler(mock_service)
        result = asyncio.run(
            handler.handle(StopSourceCommand(source_name="argentina"))
        )

        assert result["success"] is False
