"""Cattle Global DDD 采集器测试。

测试 BaseCollector 和 ArgentinaCollector：
- 采集器实例化
- collect() 数据读取与写入
- upsert_rows 去重逻辑
"""

from __future__ import annotations

import asyncio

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

    def test_all_14_collectors_in_registry(self) -> None:
        """所有 14 个采集器都应在 COLLECTOR_REGISTRY 中。"""
        expected = {
            "argentina", "brazil", "usa", "australia", "canada",
            "europe", "new_zealand", "uruguay", "climate", "comtrade",
            "fao", "mla", "oecd", "owid",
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
# upsert_rows 去重测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class _TestCollector(BaseCollector):
    """测试用采集器 —— 只测试 upsert_rows 逻辑，不访问外部 DB。"""

    source_name: str = "test_source"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    async def collect(self, **kwargs: object) -> FetchResult:
        """不执行实际采集。"""
        return FetchResult(source_name=self.source_name, table_name="test")


class TestUpsertRows:
    """upsert_rows 去重逻辑测试。"""

    def _make_collector(self, session: Session) -> _TestCollector:
        return _TestCollector(session)

    @pytest.mark.asyncio
    async def test_upsert_empty_rows(self, session: Session) -> None:
        """空行列表应返回零插入。"""
        collector = self._make_collector(session)
        result = await collector.upsert_rows("empty_test", [])
        assert result.rows_inserted == 0
        assert result.rows_skipped == 0
        assert result.rows_errors == 0
        assert result.success is True

    @pytest.mark.asyncio
    async def test_upsert_creates_table_and_inserts(self, session: Session) -> None:
        """upsert_rows 应自动创建表并插入数据。"""
        collector = self._make_collector(session)
        rows = [
            {"id": 1, "name": "Alice", "value": 100},
            {"id": 2, "name": "Bob", "value": 200},
        ]
        result = await collector.upsert_rows("create_test", rows)
        assert result.rows_inserted == 2
        assert result.rows_skipped == 0
        assert result.success is True

    @pytest.mark.asyncio
    async def test_upsert_dedup_same_rows(self, session: Session) -> None:
        """相同数据重复 upsert 应跳过（row_hash 去重）。"""
        collector = self._make_collector(session)
        rows = [
            {"id": 1, "name": "Alice", "value": 100},
            {"id": 2, "name": "Bob", "value": 200},
        ]

        # 第一次插入
        result1 = await collector.upsert_rows("dedup_test", rows)
        assert result1.rows_inserted == 2

        # 第二次插入相同数据 — 应全部跳过
        result2 = await collector.upsert_rows("dedup_test", rows)
        assert result2.rows_inserted == 0
        assert result2.rows_skipped == 2

    @pytest.mark.asyncio
    async def test_upsert_partial_dedup(self, session: Session) -> None:
        """部分重复数据 — 新行插入，旧行跳过。"""
        collector = self._make_collector(session)

        # 第一次插入 2 行
        rows1 = [
            {"id": 1, "name": "Alice", "value": 100},
            {"id": 2, "name": "Bob", "value": 200},
        ]
        result1 = await collector.upsert_rows("partial_dedup", rows1)
        assert result1.rows_inserted == 2

        # 第二次插入 3 行（2 行重复 + 1 行新）
        rows2 = [
            {"id": 1, "name": "Alice", "value": 100},
            {"id": 2, "name": "Bob", "value": 200},
            {"id": 3, "name": "Charlie", "value": 300},
        ]
        result2 = await collector.upsert_rows("partial_dedup", rows2)
        assert result2.rows_inserted == 1
        assert result2.rows_skipped == 2

    @pytest.mark.asyncio
    async def test_upsert_different_values_same_id(self, session: Session) -> None:
        """不同值但相同 id — 因 row_hash 不同，仍会尝试插入。
        
        Note: 实际行为取决于 row_hash 计算（基于全行内容）。
        不同 value 导致不同 hash → 视为新行。
        """
        collector = self._make_collector(session)

        rows1 = [{"id": 1, "name": "Alice", "value": 100}]
        result1 = await collector.upsert_rows("diff_val_test", rows1)
        assert result1.rows_inserted == 1

        # 同 id 但不同 value → row_hash 不同 → 插入
        rows2 = [{"id": 1, "name": "Alice", "value": 999}]
        result2 = await collector.upsert_rows("diff_val_test", rows2)
        assert result2.rows_inserted == 1  # 新 hash，会插入
        assert result2.rows_skipped == 0

    @pytest.mark.asyncio
    async def test_compute_row_hash_deterministic(self, session: Session) -> None:
        """同一行多次计算 row_hash 应得到相同值。"""
        collector = self._make_collector(session)
        row = {"id": 1, "name": "Alice", "value": 100}
        h1 = collector._compute_row_hash(row)
        h2 = collector._compute_row_hash(row)
        assert h1 == h2
        assert len(h1) == 32  # MD5 hex digest

    @pytest.mark.asyncio
    async def test_compute_row_hash_order_independent(self, session: Session) -> None:
        """不同 key 顺序的相同数据应得到相同 row_hash。"""
        collector = self._make_collector(session)
        row1 = {"id": 1, "name": "Alice", "value": 100}
        row2 = {"value": 100, "name": "Alice", "id": 1}
        assert collector._compute_row_hash(row1) == collector._compute_row_hash(row2)

    @pytest.mark.asyncio
    async def test_compute_row_hash_different_data(self, session: Session) -> None:
        """不同数据应产生不同 row_hash。"""
        collector = self._make_collector(session)
        h1 = collector._compute_row_hash({"id": 1, "name": "Alice"})
        h2 = collector._compute_row_hash({"id": 2, "name": "Bob"})
        assert h1 != h2


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 断点管理测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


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
            rows_added=100,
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
    async def test_save_checkpoint_accumulates_rows(self, session: Session) -> None:
        """多次 save_checkpoint() 累计 total_rows。"""
        collector = self._make_collector(session)

        await collector.save_checkpoint("acc_table", rows_added=50)
        await collector.save_checkpoint("acc_table", rows_added=30)

        cp = await collector.get_checkpoint("acc_table")
        assert cp is not None
        assert cp.total_rows == 80

    @pytest.mark.asyncio
    async def test_full_table_name(self, session: Session) -> None:
        """_full_table() 应返回正确的完整表名。"""
        collector = self._make_collector(session)
        assert collector._full_table("my_table") == "test_source_my_table"
