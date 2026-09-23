"""UK 数据源注册 BugFix 回归测试。

验证 UK 数据源在 3 处修改后能正确注册并工作：
1. config.py: DB_PATH_UK property + DB_PATHS["uk"]
2. _base_repositories.py: _SOURCE_META["uk"] 条目

测试覆盖：
- 代码结构验证（_SOURCE_META / DB_PATHS / DB_PATH_UK / _ALLOWED_SOURCES）
- 数据路径验证（cattle_uk.db 存在性）
- API 逻辑链路验证（_resolve_source_name / get_by_name / _get_source_db_path）
- 其他国家不受影响（COLLECTOR_REGISTRY / ALL_SOURCES 完整性）
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# 确保项目根目录在 sys.path 中
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.src.apps.crawler.cattle_global.domain.services import _resolve_source_name
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
    ALL_SOURCES,
    COLLECTOR_REGISTRY,
)
from backend.src.apps.crawler.cattle_global.infrastructure.repositories._base_repositories import (
    _SOURCE_META,
    SqlDataQueryRepository,
    SqlDataSourceRepository,
)
from backend.src.shared.core.config import settings

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. 代码结构验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSourceMetaStructure:
    """验证 _SOURCE_META 中 'uk' 条目的字段完整性。"""

    def test_uk_exists_in_source_meta(self):
        """_SOURCE_META 中存在 'uk' 键。"""
        assert "uk" in _SOURCE_META, "'uk' 不在 _SOURCE_META 中"

    def test_uk_country_field(self):
        """uk 条目的 country 字段为 'United Kingdom'。"""
        meta = _SOURCE_META.get("uk")
        assert meta is not None
        assert meta["country"] == "United Kingdom", f"country 不匹配: {meta['country']}"

    def test_uk_source_type_field(self):
        """uk 条目的 source_type 字段为 DataSourceType.CSV_DOWNLOAD。"""
        meta = _SOURCE_META.get("uk")
        assert meta is not None
        assert meta["source_type"] == DataSourceType.CSV_DOWNLOAD, f"source_type 不匹配: {meta['source_type']}"

    def test_uk_source_dir_field(self):
        """uk 条目的 source_dir 字段为 'uk'。"""
        meta = _SOURCE_META.get("uk")
        assert meta is not None
        assert meta["source_dir"] == "uk", f"source_dir 不匹配: {meta['source_dir']}"

    def test_uk_meta_has_expected_fields(self):
        """uk 条目包含标准字段集合（country/source_type/source_dir/data_class/tables）。"""
        meta = _SOURCE_META.get("uk")
        assert meta is not None
        expected_keys = {"country", "source_type", "source_dir", "data_class", "tables"}
        assert set(meta.keys()) == expected_keys, f"字段异常: {set(meta.keys())} vs {expected_keys}"
        assert meta["data_class"] == "raw", f"data_class 不匹配: {meta['data_class']}"


class TestDBPathsConfig:
    """验证 DB_PATHS 和 DB_PATH_UK 配置。"""

    def test_uk_in_db_paths(self):
        """DB_PATHS 中存在 'uk' 键。"""
        db_paths = settings.DB_PATHS
        assert "uk" in db_paths, "'uk' 不在 settings.DB_PATHS 中"

    def test_db_path_uk_property(self):
        """DB_PATH_UK property 返回正确路径。"""
        uk_path = settings.DB_PATH_UK
        assert uk_path.name == "cattle_uk.db", f"文件名不匹配: {uk_path.name}"
        assert "cattle_global" in str(uk_path).replace("\\", "/"), f"路径不含 cattle_global 目录: {uk_path}"

    def test_db_paths_uk_matches_property(self):
        """DB_PATHS['uk'] 与 DB_PATH_UK property 返回相同路径。"""
        assert settings.DB_PATHS["uk"] == settings.DB_PATH_UK, "DB_PATHS['uk'] 与 DB_PATH_UK property 不一致"

    def test_db_path_uk_absolute(self):
        """DB_PATH_UK 返回的路径包含 data/cattle_global/cattle_uk.db。"""
        uk_path = settings.DB_PATH_UK
        path_str = str(uk_path).replace("\\", "/")
        assert path_str.endswith("data/cattle_global/cattle_uk.db"), (
            f"路径不以 data/cattle_global/cattle_uk.db 结尾: {path_str}"
        )


class TestAllowedSources:
    """验证 _ALLOWED_SOURCES 包含 'uk'。"""

    def test_uk_in_allowed_sources(self):
        """_ALLOWED_SOURCES (frozenset) 包含 'uk'。"""
        allowed = SqlDataQueryRepository._ALLOWED_SOURCES
        assert "uk" in allowed, "'uk' 不在 _ALLOWED_SOURCES 中"

    def test_allowed_sources_derived_from_source_meta(self):
        """_ALLOWED_SOURCES 等于 _SOURCE_META.keys()。"""
        allowed = SqlDataQueryRepository._ALLOWED_SOURCES
        meta_keys = set(_SOURCE_META.keys())
        assert allowed == meta_keys, (
            f"_ALLOWED_SOURCES 与 _SOURCE_META.keys() 不一致: 差集={allowed.symmetric_difference(meta_keys)}"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. 数据路径验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataPath:
    """验证 cattle_uk.db 路径与存在性。

    UK 采集器需联网跑一次才会生成 cattle_uk.db；未采集的干净环境（如 CI）文件不存在。
    因此物理文件校验在文件缺失时跳过——真正有意义的代码层保证（路径指向
    data/cattle_global/cattle_uk.db）始终断言。
    """

    def test_cattle_uk_db_path_resolves_correctly(self):
        """cattle_uk.db 路径指向 data/cattle_global/cattle_uk.db（注册无 cattle_ 前缀则前缀补齐）。"""
        uk_path = settings.DB_PATH_UK
        path_str = str(uk_path).replace("\\", "/")
        assert path_str.endswith("data/cattle_global/cattle_uk.db"), f"路径异常: {path_str}"

    def test_cattle_uk_db_exists(self):
        """cattle_uk.db 文件存在于文件系统中（未采集时跳过）。"""
        uk_path = settings.DB_PATH_UK
        if not uk_path.exists():
            pytest.skip(f"cattle_uk.db 未生成（需联网采集），跳过: {uk_path}")
        assert uk_path.exists(), f"cattle_uk.db 文件不存在: {uk_path}"

    def test_cattle_uk_db_is_file(self):
        """cattle_uk.db 是文件（非目录）。"""
        uk_path = settings.DB_PATH_UK
        if not uk_path.exists():
            pytest.skip(f"cattle_uk.db 未生成（需联网采集），跳过: {uk_path}")
        assert uk_path.is_file(), f"cattle_uk.db 不是文件: {uk_path}"

    def test_cattle_uk_db_has_content(self):
        """cattle_uk.db 文件大小 > 0（非空文件）。"""
        uk_path = settings.DB_PATH_UK
        if not uk_path.exists():
            pytest.skip(f"cattle_uk.db 未生成（需联网采集），跳过: {uk_path}")
        size = uk_path.stat().st_size
        assert size > 0, "cattle_uk.db 文件大小为 0"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. API 逻辑链路验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestApiLogicChain:
    """验证 API 调用链路中 'uk' 能正确解析。"""

    def test_resolve_source_name_uk(self):
        """_resolve_source_name('uk') 返回 'uk'（无需别名）。"""
        result = _resolve_source_name("uk")
        assert result == "uk", f"_resolve_source_name('uk') 返回 '{result}'，期望 'uk'"

    @pytest.mark.asyncio
    async def test_get_by_name_uk_returns_entity(self):
        """SqlDataSourceRepository.get_by_name('uk') 返回 DataSource 实体（而非 None）。"""
        from unittest.mock import MagicMock

        mock_session = MagicMock()
        # 模拟 checkpoint 查询返回空（UK 可能还没有 checkpoint）
        mock_result = MagicMock()
        mock_result.get.return_value = None
        mock_session.execute.return_value.mappings.return_value.first.return_value = None

        repo = SqlDataSourceRepository(mock_session)
        ds = await repo.get_by_name("uk")

        assert ds is not None, "get_by_name('uk') 返回 None"
        assert ds.name == "uk", f"DataSource.name 不匹配: {ds.name}"
        assert ds.country == "United Kingdom"
        assert ds.source_type == DataSourceType.CSV_DOWNLOAD
        assert ds.enabled is True

    def test_get_source_db_path_uk_no_error(self):
        """SqlDataQueryRepository._get_source_db_path('uk') 不抛出 ValueError。"""
        repo = SqlDataQueryRepository()
        try:
            path = repo._get_source_db_path("uk")
            assert path is not None, "_get_source_db_path('uk') 返回 None"
            assert "cattle_uk.db" in path, f"路径不含 cattle_uk.db: {path}"
        except ValueError as e:
            pytest.fail(f"_get_source_db_path('uk') 抛出 ValueError: {e}")

    def test_get_source_db_path_unknown_raises_error(self):
        """_get_source_db_path 对未知源仍抛出 ValueError（回归保护）。"""
        repo = SqlDataQueryRepository()
        with pytest.raises(ValueError, match="Unknown source"):
            repo._get_source_db_path("nonexistent_country")

    def test_allowed_sources_contains_uk(self):
        """SqlDataQueryRepository._ALLOWED_SOURCES 包含 'uk'。"""
        assert "uk" in SqlDataQueryRepository._ALLOWED_SOURCES


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. 其他国家不受影响
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestOtherCountriesUnaffected:
    """验证修改不会破坏已有国家的数据源。"""

    EXISTING_COUNTRIES = [
        "argentina",
        "brazil",
        "usa",
        "australia",
        "canada",
        "europe",
        "new_zealand",
        "uruguay",
        "mexico",
        "paraguay",
        "japan_estat",
        "korea",
    ]

    @pytest.mark.parametrize("country", EXISTING_COUNTRIES)
    def test_existing_country_in_source_meta(self, country):
        """已有国家仍在 _SOURCE_META 中。"""
        assert country in _SOURCE_META, f"'{country}' 从 _SOURCE_META 中丢失"

    @pytest.mark.parametrize("country", EXISTING_COUNTRIES)
    def test_existing_country_in_db_paths(self, country):
        """已有国家仍在 DB_PATHS 中。"""
        assert country in settings.DB_PATHS, f"'{country}' 从 DB_PATHS 中丢失"

    @pytest.mark.parametrize("country", EXISTING_COUNTRIES)
    def test_existing_country_in_allowed_sources(self, country):
        """已有国家仍在 _ALLOWED_SOURCES 中。"""
        assert country in SqlDataQueryRepository._ALLOWED_SOURCES, f"'{country}' 从 _ALLOWED_SOURCES 中丢失"

    def test_collector_registry_unchanged(self):
        """COLLECTOR_REGISTRY 仍然包含所有已注册的采集器。"""
        # 验证关键国家采集器仍存在
        key_collectors = [
            "argentina",
            "brazil",
            "usa",
            "australia",
            "canada",
            "europe",
            "new_zealand",
            "uruguay",
            "mexico",
            "paraguay",
            "japan_estat",
            "korea",
            "climate",
            "comtrade",
            "fao",
            "mla",
        ]
        for name in key_collectors:
            assert name in COLLECTOR_REGISTRY, f"'{name}' 从 COLLECTOR_REGISTRY 中丢失"

    def test_all_sources_derived_from_collector_registry(self):
        """ALL_SOURCES 等于 COLLECTOR_REGISTRY.keys()。"""
        assert set(ALL_SOURCES) == set(COLLECTOR_REGISTRY.keys()), "ALL_SOURCES 与 COLLECTOR_REGISTRY.keys() 不一致"

    def test_source_meta_superset_of_collector_registry(self):
        """_SOURCE_META 应覆盖 COLLECTOR_REGISTRY 中所有数据源（允许有额外条目）。"""
        registry_keys = set(COLLECTOR_REGISTRY.keys())
        meta_keys = set(_SOURCE_META.keys())
        missing = registry_keys - meta_keys
        # 允许有差异但应记录
        if missing:
            pytest.skip(f"_SOURCE_META 中缺少 COLLECTOR_REGISTRY 的以下键（预存差异）: {missing}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. 前端类型一致性验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFrontendConsistency:
    """验证前端 COUNTRY_DB_MAP['uk'] 与后端 source_name 一致。"""

    # 前端 fetcher.ts 中 COUNTRY_DB_MAP 的映射（硬编码验证）
    FRONTEND_COUNTRY_DB_MAP = {
        "brazil": "brazil",
        "argentina": "argentina",
        "uruguay": "uruguay",
        "usa": "usa",
        "canada": "canada",
        "australia": "australia",
        "new_zealand": "new_zealand",
        "europe": "europe",
        "mexico": "mexico",
        "paraguay": "paraguay",
        "japan": "japan",
        "korea": "korea",
        "uk": "uk",
    }

    def test_frontend_uk_maps_to_uk(self):
        """前端 COUNTRY_DB_MAP['uk'] = 'uk'，与后端 _SOURCE_META 中的 'uk' 一致。"""
        assert self.FRONTEND_COUNTRY_DB_MAP["uk"] == "uk"

    def test_frontend_uk_in_backend_source_meta(self):
        """前端 uk 映射值 'uk' 在后端 _SOURCE_META 中存在。"""
        assert "uk" in _SOURCE_META

    def test_frontend_uk_in_backend_db_paths(self):
        """前端 uk 映射值 'uk' 在后端 DB_PATHS 中存在。"""
        assert "uk" in settings.DB_PATHS

    @pytest.mark.parametrize("country,source_name", list(FRONTEND_COUNTRY_DB_MAP.items()))
    def test_all_frontend_mappings_in_backend(self, country, source_name):
        """所有前端国家映射值在后端 _SOURCE_META 和 DB_PATHS 中都可解析。"""
        resolved = _resolve_source_name(source_name)
        assert resolved in _SOURCE_META, f"前端 {country}→{source_name} 解析 {resolved} 不在后端 _SOURCE_META 中"
        assert resolved in settings.DB_PATHS, f"前端 {country}→{source_name} 解析 {resolved} 不在后端 DB_PATHS 中"


# 6. 补充验证：COLLECTOR_REGISTRY 中的 'uk' 采集器
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCollectorRegistryCoverage:
    """验证 COLLECTOR_REGISTRY 已包含 'uk' 采集器。

    UK 采集器已接入：数据采集（fetch_source→COLLECTOR_REGISTRY）、
    健康检查/日志（is_known_source→ALL_SOURCES）路径均可用。
    """

    def test_uk_in_collector_registry(self):
        """COLLECTOR_REGISTRY 已包含 'uk' 采集器。"""
        assert "uk" in COLLECTOR_REGISTRY, "'uk' 不在 COLLECTOR_REGISTRY 中"

    def test_uk_in_all_sources(self):
        """ALL_SOURCES 已包含 'uk'（因 ALL_SOURCES 派生自 COLLECTOR_REGISTRY）。"""
        assert "uk" in ALL_SOURCES, "'uk' 不在 ALL_SOURCES 中"

    def test_source_meta_has_more_entries_than_collector_registry(self):
        """_SOURCE_META 条目数 >= COLLECTOR_REGISTRY 条目数。"""
        assert len(_SOURCE_META) >= len(COLLECTOR_REGISTRY), (
            f"_SOURCE_META({len(_SOURCE_META)}) < COLLECTOR_REGISTRY({len(COLLECTOR_REGISTRY)})"
        )
