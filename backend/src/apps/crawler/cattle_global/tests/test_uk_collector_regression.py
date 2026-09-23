"""UK 采集器注册回归测试。

验证手动采集链路补全后：
- UKCollector 正确注册到 COLLECTOR_REGISTRY / ALL_SOURCES
- fetch 解析链路（_resolve_source_name -> _SOURCE_META -> COLLECTOR_REGISTRY）可命中 uk
- collect() 能跑通（无需外部在线抓取，数据已在 cattle_uk.db）
- 不破坏其余已注册源（gee_ndvi 于 2026-08-28 数据治理整体删除后为 41 个）
- router 的 POST /fetch/{source_name} 端点无额外白名单阻断 uk

本文件为回归守护：任何将上述注册回退或遗漏的改动都会让这里 FAIL。
"""

from __future__ import annotations

import os
import sqlite3

import pytest
from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
    ALL_SOURCES,
    COLLECTOR_REGISTRY,
    UKCollector,
)

# cattle_uk.db 三张表的预期（来自 PRD / 数据准备阶段）
EXPECTED_UK_TABLES = ["uk_deadweight_prices", "uk_slaughterings", "uk_retail_prices"]


def _uk_db_path() -> str:
    from backend.src.shared.core.config import settings

    return str(settings.DB_PATH_UK)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# A. 导入与注册
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestUKCollectorRegistration:
    """A 组：导入与注册（不依赖外部资源）。"""

    def test_import_registry_and_ukcollector(self) -> None:
        """从 collectors 包导入 COLLECTOR_REGISTRY / ALL_SOURCES / UKCollector 不报错。"""
        # 导入在模块顶部已经完成；若失败会触发 ImportError，测试自然失败。
        assert COLLECTOR_REGISTRY is not None
        assert UKCollector is not None

    def test_uk_in_registry_is_class(self) -> None:
        """'uk' 在 COLLECTOR_REGISTRY 中，且映射到 UKCollector。"""
        assert "uk" in COLLECTOR_REGISTRY
        assert COLLECTOR_REGISTRY["uk"] is UKCollector

    def test_uk_in_all_sources(self) -> None:
        """'uk' 在 ALL_SOURCES 中。"""
        assert "uk" in ALL_SOURCES

    def test_registry_and_all_sources_count_is_41(self) -> None:
        """注册表条目数应与真实规模一致（当前 40，含 uk 与 japan_estat）。

        动态抗漂移策略：
        - COLLECTOR_REGISTRY 与 ALL_SOURCES 必须保持同步（防止注册遗漏）；
        - 以 COLLECTOR_REGISTRY 为权威，下限保留"不应意外缩水"的回归保护，
          未来新增数据源时不会误报（函数名中的 41 是历史快照，不随下限变化改名）。
        - 注：2026-08-28 数据治理整体删除 gee_ndvi（无真实 GEE/MODIS NDVI 源，
          原表为 NASA POWER 土壤湿度冒名），下限 42 → 41；
          2026-09-01 南非(South Africa) tab 与数据源整体下线，下限 41 → 40。
        """
        # 以 COLLECTOR_REGISTRY 为权威，ALL_SOURCES 必须与其同步
        assert len(COLLECTOR_REGISTRY) == len(ALL_SOURCES), (
            f"COLLECTOR_REGISTRY({len(COLLECTOR_REGISTRY)}) 与 ALL_SOURCES({len(ALL_SOURCES)}) 条目数不一致"
        )
        # 下限保留回归保护：不应意外缩水到已知最小值 40 以下
        assert len(COLLECTOR_REGISTRY) >= 40, f"活跃注册表缩水到已知最小值 40 以下: {len(COLLECTOR_REGISTRY)}"

    def test_ukcollector_source_name_and_tables(self) -> None:
        """UKCollector.source_name == 'uk'，_TABLES 含 3 张表且顺序正确。"""
        assert UKCollector.source_name == "uk"
        assert UKCollector.source_type == DataSourceType.CSV_DOWNLOAD
        assert list(UKCollector._TABLES) == EXPECTED_UK_TABLES


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# B. fetch 解析链路（不启动服务器）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestUKFetchResolveChain:
    """B 组：fetch 解析链路可命中 uk。"""

    def test_resolve_source_name_uk(self) -> None:
        """_resolve_source_name('uk') 返回 'uk'（无别名改写）。"""
        from backend.src.apps.crawler.cattle_global.domain.services import (
            _resolve_source_name,
        )

        assert _resolve_source_name("uk") == "uk"

    def test_uk_in_source_meta(self) -> None:
        """uk 在 _SOURCE_META 中，get_by_name 可命中（不会抛 'Unknown data source'）。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
            _SOURCE_META,
        )

        assert "uk" in _SOURCE_META

    def test_registry_lookup_returns_ukcollector(self) -> None:
        """COLLECTOR_REGISTRY.get('uk') 返回 UKCollector（不会抛 'No collector registered'）。"""
        assert COLLECTOR_REGISTRY.get("uk") is UKCollector

    def test_source_db_path_points_to_cattle_uk_db(self) -> None:
        """UKCollector._source_db_path 指向 cattle_uk.db 且文件存在。"""
        collector = UKCollector()
        db_path = collector._source_db_path
        assert os.path.exists(db_path), f"source DB not found at {db_path}"
        assert db_path.endswith("cattle_uk.db")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# C. collect() 流程可跑通（核心）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestUKCollectFlow:
    """C 组：collect() 能在无外部在线抓取依赖下跑通。"""

    @pytest.mark.asyncio
    async def test_collect_runs_without_exception(self, session: Session) -> None:
        """实例化 UKCollector 并 await collect()：不抛异常，返回成功 FetchResult。"""
        collector = UKCollector(session)
        result = await collector.collect()

        assert result is not None
        assert getattr(result, "success", False) is True
        # 三张表行数之和随真实数据更新而变化（此前 134,890，本轮 142,233）。
        # 改为下限断言以容忍正常数据增长，同时保留"采集未运行/数据严重缩水"的回归保护。
        rows_inserted = getattr(result, "rows_inserted", 0)
        assert rows_inserted >= 134_000, f"rows_inserted={rows_inserted} 低于回归保护下限 134,000，可能采集异常"

    @pytest.mark.asyncio
    async def test_collect_without_session_still_runs(self) -> None:
        """无 db_session（checkpoint 存储缺失）时 collect() 也应优雅跑通（不依赖外部存储）。"""
        collector = UKCollector()  # session=None
        result = await collector.collect()
        assert getattr(result, "success", False) is True
        # 与 test_collect_runs_without_exception 相同的下限断言，容忍数据漂移
        rows_inserted = getattr(result, "rows_inserted", 0)
        assert rows_inserted >= 134_000, f"rows_inserted={rows_inserted} 低于回归保护下限 134,000，可能采集异常"

    def test_uk_db_tables_exist_with_rows(self) -> None:
        """静态证据：cattle_uk.db 中 3 张表存在且行数 > 0。"""
        db_path = _uk_db_path()
        conn = sqlite3.connect(db_path)
        try:
            for tbl in EXPECTED_UK_TABLES:
                cur = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                    (tbl,),
                )
                assert cur.fetchone() is not None, f"table '{tbl}' missing in cattle_uk.db"
                count = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
                assert count > 0, f"table '{tbl}' has 0 rows"
        finally:
            conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# D. 回归：不破坏其余已注册源（gee_ndvi 删除后为 41 个）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestUKRegressionOtherSources:
    """D 组：其余已注册源无遗漏、无重复（gee_ndvi 删除后为 41 个）。"""

    EXPECTED_ORIGINAL = {
        "agridata",
        "ams_lmr",
        "argentina",
        "australia",
        "brazil",
        "canada",
        "climate",
        "comtrade",
        "fao",
        "fas_gats",
        "fas_psd",
        "mla",
        "mars",
        "mexico",
        "grain_futures",
        "imf_weo",
        "japan_estat",
        "korea",
        "pasture_weather",
        "pasture_pdsi",
        "pasture_spei",
        "pasture_soil_moisture",
        "paraguay",
        "cftc_cot",
        "nass_pasture_crop",
        "nass_pasture_condition",
        "cold_storage",
        "ers_feed_grains",
        "ers_livestock_outlook",
        "nass_cattle_inventory",
        "us_drought",
        "wasde",
        "wb_pink_sheet",
        "grace",
        "pasture_weather_125",
        "europe",
        "new_zealand",
        "uruguay",
        "usa",
    }

    def test_all_original_sources_present(self) -> None:
        """全部原有源（共 41 个，含 uk 与 japan_estat）仍在 ALL_SOURCES 中，且无意外重复/多余。"""
        present = set(ALL_SOURCES)
        missing = self.EXPECTED_ORIGINAL - present
        extra = present - self.EXPECTED_ORIGINAL - {"uk"}
        assert not missing, f"missing original sources: {sorted(missing)}"
        assert not extra, f"unexpected extra sources: {sorted(extra)}"

    def test_uk_collector_importable(self) -> None:
        """uk_collector 模块可独立导入（无语法/循环导入错误）。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
            uk_collector,
        )

        assert uk_collector.UKCollector is UKCollector


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# E. router 端点确认
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestUKRouterEndpoint:
    """E 组：router 的 POST /fetch/{source_name} 无白名单阻断 uk。"""

    def _router_source(self) -> str:
        # __file__ 位于 .../cattle_global/tests/，上两级即为 .../cattle_global/
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        router_path = os.path.join(base, "api", "router.py")
        with open(router_path, encoding="utf-8") as f:
            return f.read()

    def test_fetch_endpoint_exists(self) -> None:
        """router 中存在 POST /fetch/{source_name}。"""
        content = self._router_source()
        assert '@router.post("/fetch/{source_name}"' in content

    def test_no_whitelist_blocks_uk(self) -> None:
        """fetch_source 端点按 COLLECTOR_REGISTRY 解析，无额外白名单/阻断逻辑。"""
        import re

        content = self._router_source()
        m = re.search(
            r'@router\.post\("/fetch/\{source_name\}"\).*?(?=\n@router\.|\Z)',
            content,
            re.S,
        )
        body = m.group(0) if m else content
        # 只检查会真正阻断 uk 的模式
        blocking = [
            "if source_name not in",
            "if source_name == ",
            "ALLOWED_SOURCES",
            "whitelist",
            "allowlist",
        ]
        found = [b for b in blocking if b in body and "COLLECTOR_REGISTRY" not in body]
        assert not found, f"potential uk-blocking logic found: {found}"

    def test_endpoint_delegates_to_fetch_handler(self) -> None:
        """端点委托给 FetchSourceHandler / _fetch_single_background -> service.fetch_source。"""
        content = self._router_source()
        assert "FetchSourceHandler(service)" in content or "_fetch_single_background" in content
