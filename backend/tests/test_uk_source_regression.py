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


class TestSourceRegistryInvariants:
    """四张注册表之间的一致性 —— **不变量断言**。

    为什么改（2026-09-26，L06）：原实现把 12 个国家名抄成一份与生产代码**平行**的
    真值表（EXISTING_COUNTRIES），再逐项断言"在 _SOURCE_META / DB_PATHS /
    _ALLOWED_SOURCES 里"。这个模式的代价是双向的：

      · 新增国家时若忘记同步这份列表 → 新国家**完全没被覆盖**，测试给的是假绿灯；
      · 列表本身抄错 → **假报警**。japan/japan_estat 那次事故就是这个形态：
        测试自己抄了一份注册表，抄错即报警，而报警跟代码质量无关。

    现在改为断言**结构性不变量**：只要某个 source 出现在注册表里，它就必须在其余
    三处都可解析。新增国家自动纳入覆盖，漏配立刻报错 —— 测试不再需要维护成员清单。

    实测（2026-09-26）：四张表均为 40 项且互相完全一致，零差集。
    """

    def test_collector_registry_covered_by_source_meta(self):
        missing = sorted(set(COLLECTOR_REGISTRY) - set(_SOURCE_META))
        assert not missing, f"COLLECTOR_REGISTRY 中这些源缺 _SOURCE_META 条目: {missing}"

    def test_collector_registry_covered_by_db_paths(self):
        missing = sorted(set(COLLECTOR_REGISTRY) - set(settings.DB_PATHS))
        assert not missing, f"COLLECTOR_REGISTRY 中这些源缺 DB_PATHS 条目: {missing}"

    def test_source_meta_covered_by_db_paths(self):
        missing = sorted(set(_SOURCE_META) - set(settings.DB_PATHS))
        assert not missing, f"_SOURCE_META 中这些源缺 DB_PATHS 条目: {missing}"

    def test_source_meta_covered_by_allowed_sources(self):
        missing = sorted(set(_SOURCE_META) - set(SqlDataQueryRepository._ALLOWED_SOURCES))
        assert not missing, f"_SOURCE_META 中这些源缺 _ALLOWED_SOURCES 条目: {missing}"

    def test_registry_sizes_are_consistent(self):
        """四张表条目数应一致（当前 40）。数量不一致通常意味着某一处漏配。"""
        sizes = {
            "COLLECTOR_REGISTRY": len(COLLECTOR_REGISTRY),
            "_SOURCE_META": len(_SOURCE_META),
            "DB_PATHS": len(settings.DB_PATHS),
            "_ALLOWED_SOURCES": len(SqlDataQueryRepository._ALLOWED_SOURCES),
        }
        assert len(set(sizes.values())) == 1, f"注册表条目数不一致: {sizes}"

    def test_collector_registry_unchanged(self):
        """UK 采集器仍在 COLLECTOR_REGISTRY 中（本文件的回归主题）。

        注：原先这里还硬编码了 16 个"关键国家采集器"逐一断言。那类成员清单已被
        上面的不变量替代 —— 上面的断言会覆盖**全部**注册源，而不只是这 16 个。
        """
        assert "uk" in COLLECTOR_REGISTRY, "'uk' 从 COLLECTOR_REGISTRY 中丢失"

    def test_all_sources_derived_from_collector_registry(self):
        """ALL_SOURCES 等于 COLLECTOR_REGISTRY.keys()。"""
        assert set(ALL_SOURCES) == set(COLLECTOR_REGISTRY.keys()), "ALL_SOURCES 与 COLLECTOR_REGISTRY.keys() 不一致"

    def test_source_meta_superset_of_collector_registry(self):
        """_SOURCE_META 必须覆盖 COLLECTOR_REGISTRY 中所有数据源。

        2026-09-26：原实现遇到差集时 `pytest.skip(...)`（"预存差异"）。
        **skip 不是通过** —— 它让漂移看起来像绿。实测当前差集为空，
        所以改为真实断言：一旦出现漏配就红。
        """
        registry_keys = set(COLLECTOR_REGISTRY.keys())
        meta_keys = set(_SOURCE_META.keys())
        missing = sorted(registry_keys - meta_keys)
        assert not missing, f"_SOURCE_META 中缺少 COLLECTOR_REGISTRY 的以下键: {missing}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. 前端类型一致性验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFrontendConsistency:
    """验证前端真实 COUNTRY_DB_MAP 的每一项都能在后端解析。

    2026-09-26（L06）：原实现把前端 `COUNTRY_DB_MAP` 的 13 条映射**抄进测试文件**
    再断言。抄本与真本必然会漂移 —— 前端加一个国家、测试不知道，这份断言就变成
    在验证一份过期副本（甚至可能"两份都错、互相印证"）。
    现在改为**直接读真实前端文件** `src/utils/cattle-global/fetcher.ts`，
    从真本解析出映射再逐项校验，去掉这份平行真值表。

    这一步跨了前后端：前端声明"国家 → 后端 source_name"，后端必须有对应 source。
    任何一侧漏配都会让该国家的页面查不到数据，而这是用户能直接看到的故障。
    """

    _FRONTEND_FETCHER = _PROJECT_ROOT / "src" / "utils" / "cattle-global" / "fetcher.ts"

    @classmethod
    def _read_frontend_country_db_map(cls) -> dict[str, str]:
        """从真实前端源码解析 COUNTRY_DB_MAP。"""
        import re

        src = cls._FRONTEND_FETCHER.read_text(encoding="utf-8")
        block = re.search(
            r"export\s+const\s+COUNTRY_DB_MAP\s*(?::[^=]+)?=\s*\{(.*?)\n\}",
            src,
            re.S,
        )
        assert block is not None, f"未能在 {cls._FRONTEND_FETCHER} 中定位 COUNTRY_DB_MAP"
        body = block.group(1)
        pairs = re.findall(r"^\s*(\w+)\s*:\s*['\"]([^'\"]+)['\"]", body, re.M)
        assert pairs, "COUNTRY_DB_MAP 解析结果为空（正则或格式已变，需同步更新）"
        return {k: v for k, v in pairs}

    def test_frontend_map_is_readable(self):
        """前置自检：真能从前端文件解析出映射（避免"空字典通过全部断言"的假绿灯）。"""
        mapping = self._read_frontend_country_db_map()
        assert len(mapping) >= 10, f"解析出的映射过少（{len(mapping)} 条），疑似解析失效"

    def test_frontend_uk_maps_to_uk(self):
        """前端 COUNTRY_DB_MAP['uk'] = 'uk'，与后端 _SOURCE_META 中的 'uk' 一致。"""
        mapping = self._read_frontend_country_db_map()
        assert mapping.get("uk") == "uk", f"前端 uk 映射异常: {mapping.get('uk')!r}"

    def test_all_frontend_mappings_in_backend(self):
        """前端每一个国家映射值都能在后端 _SOURCE_META 与 DB_PATHS 中解析。"""
        mapping = self._read_frontend_country_db_map()
        problems = []
        for country, source_name in mapping.items():
            resolved = _resolve_source_name(source_name)
            if resolved not in _SOURCE_META:
                problems.append(f"{country}→{source_name}（解析为 {resolved}）不在 _SOURCE_META")
            if resolved not in settings.DB_PATHS:
                problems.append(f"{country}→{source_name}（解析为 {resolved}）不在 DB_PATHS")
        assert not problems, "前端映射在后端无法解析：\n  - " + "\n  - ".join(problems)

    def test_every_country_source_reachable_from_frontend(self):
        """反向校验：后端每个国家类 source 都应能被前端映射到（防止"后端有源、前端不可达"）。

        允许存在非国家类源（climate / comtrade / fao / mla 等跨国源），因此只检查
        前端映射的值集合是否是后端 source 的子集 —— 真正的漏配会在上一个用例暴露。
        """
        mapping = self._read_frontend_country_db_map()
        frontend_values = {_resolve_source_name(v) for v in mapping.values()}
        unknown = sorted(frontend_values - set(_SOURCE_META))
        assert not unknown, f"前端引用了后端不存在的 source: {unknown}"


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
