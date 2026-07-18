"""Cattle Global DDD 采集器测试。

测试 BaseCollector 和 ArgentinaCollector：
- 采集器实例化
- collect() 数据读取与写入
- 断点管理
"""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import COLLECTOR_REGISTRY

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BaseCollector 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestBaseCollector:
    """BaseCollector 基类测试（通过具体子类验证）。"""

    def test_argentina_collector_in_registry(self) -> None:
        """ArgentinaCollector 应在 COLLECTOR_REGISTRY 中注册。"""
        assert "argentina" in COLLECTOR_REGISTRY
        collector_cls = COLLECTOR_REGISTRY["argentina"]
        assert issubclass(collector_cls, BaseCollector)

    def test_all_27_collectors_in_registry(self) -> None:
        """所有 27 个采集器都应在 COLLECTOR_REGISTRY 中。"""
        expected = {
            "argentina",
            "brazil",
            "usa",
            "australia",
            "canada",
            "europe",
            "new_zealand",
            "uruguay",
            "climate",
            "comtrade",
            "fao",
            "mla",
            "mars",
            "grain_futures",
            "pasture_weather",
            "pasture_pdsi",
            "pasture_spei",
            "pasture_ndvi",
            "cftc_cot",
            "nass_pasture_crop",
            "nass_pasture_condition",
            "cold_storage",
            "ers_feed_grains",
            "ers_livestock_outlook",
            "nass_cattle_inventory",
            "us_drought",
            "oecd",
        }
        registered = set(COLLECTOR_REGISTRY.keys())
        assert registered == expected

    def test_argentina_collector_instantiate(self, session: Session) -> None:
        """ArgentinaCollector 应能正常实例化。"""
        collector_cls = COLLECTOR_REGISTRY["argentina"]
        collector = collector_cls(session)
        assert collector is not None
        assert collector.source_name == "argentina"
        assert collector.source_type == DataSourceType.CSV_DOWNLOAD

    def test_usa_collector_api_type(self, session: Session) -> None:
        """USACollector 类型应为 API。"""
        collector_cls = COLLECTOR_REGISTRY["usa"]
        collector = collector_cls(session)
        assert collector.source_type == DataSourceType.API

    def test_all_collectors_have_source_name(self, session: Session) -> None:
        """所有采集器都应设置 source_name。"""
        for name, cls in COLLECTOR_REGISTRY.items():
            collector = cls(session)
            assert collector.source_name == name, f"{name} collector source_name mismatch"
            assert collector.source_name != "", f"{name} collector has empty source_name"

    def test_all_collectors_have_source_type(self, session: Session) -> None:
        """所有采集器都应设置 source_type。"""
        for name, cls in COLLECTOR_REGISTRY.items():
            collector = cls(session)
            assert isinstance(collector.source_type, DataSourceType), (
                f"{name} collector source_type is not DataSourceType"
            )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 断点管理测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class _TestCollector(BaseCollector):
    """测试用采集器 —— 只测试断点管理逻辑，不访问外部 DB。"""

    source_name: str = "test_source"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    async def collect(self, **kwargs: object) -> FetchResult:
        """不执行实际采集。"""
        return FetchResult(source_name=self.source_name, table_name="test")


class TestCheckpointManagement:
    """BaseCollector 断点管理测试。"""

    def _make_collector(self, session: Session) -> _TestCollector:
        return _TestCollector(session)

    @pytest.mark.asyncio
    async def test_get_checkpoint_none_for_new_table(self, session: Session) -> None:
        """新表应返回 None 检查点。"""
        collector = self._make_collector(session)
        cp = await collector.get_checkpoint("new_table")
        assert cp is None

    @pytest.mark.asyncio
    async def test_save_and_get_checkpoint(self, session: Session) -> None:
        """save_checkpoint() 后 get_checkpoint() 应能读取。"""
        collector = self._make_collector(session)

        await collector.save_checkpoint(
            table_name="test_table",
            last_key="2026-01-01",
            total_rows=100,
            extra_state='{"ok": true}',
        )

        cp = await collector.get_checkpoint("test_table")
        assert cp is not None
        assert cp.source_name == "test_source"
        assert cp.table_name == "test_table"
        assert cp.last_key == "2026-01-01"
        assert cp.total_rows == 100
        assert cp.extra_state == '{"ok": true}'
        assert cp.last_fetched is not None

    @pytest.mark.asyncio
    async def test_save_checkpoint_sets_rows(self, session: Session) -> None:
        """多次 save_checkpoint() 设置 total_rows 为最后一次的值（非累加）。"""
        collector = self._make_collector(session)

        await collector.save_checkpoint("acc_table", total_rows=50)
        await collector.save_checkpoint("acc_table", total_rows=30)

        cp = await collector.get_checkpoint("acc_table")
        assert cp is not None
        assert cp.total_rows == 30

    @pytest.mark.asyncio
    async def test_full_table_name(self, session: Session) -> None:
        """_full_table() 应返回正确的完整表名。"""
        collector = self._make_collector(session)
        assert collector._full_table("my_table") == "test_source_my_table"
