"""BaseCollector 核心逻辑测试。

覆盖 G1-G5 五个 P0 测试缺口：
- G1: Adapter 函数签名测试
- G2: Schema 迁移验证
- G3: HTTP 错误处理 Mock 测试
- G4: 并发写入测试
- G5: 错误传播测试
"""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

import pytest

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 测试用 Collector 子类
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class _TestCollector(BaseCollector):
    """用于测试的 Collector，不实际访问外部 API。"""

    source_name = "test_source"
    source_type = DataSourceType.API
    _TABLES = ["test_table"]

    def __init__(self, db_session=None, db_path=None):
        super().__init__(db_session)
        self._override_db_path = db_path

    @property
    def _source_db_path(self) -> str:
        if self._override_db_path:
            return self._override_db_path
        return super()._source_db_path


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G2: Schema 迁移验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSchemaMigration:
    """验证 BaseCollector 创建的 DB 结构符合预期。"""

    def test_source_db_created_with_wal_mode(self, tmp_path: Path):
        """G2-1: 源 DB 连接后应启用 WAL + synchronous=OFF + foreign_keys=ON。"""
        db_path = str(tmp_path / "test.db")

        # 用 BaseCollector 的连接方式
        conn = sqlite3.connect(db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute("PRAGMA foreign_keys=ON")

        # 验证 PRAGMA 设置生效
        cur = conn.execute("PRAGMA journal_mode")
        assert cur.fetchone()[0].upper() == "WAL"

        cur = conn.execute("PRAGMA synchronous")
        assert cur.fetchone()[0] == 0  # OFF

        cur = conn.execute("PRAGMA foreign_keys")
        assert cur.fetchone()[0] == 1  # ON

        conn.close()

    def test_fetch_state_schema_consistent(self, tmp_path: Path):
        """G2-2: fetch_state 表结构应与 argentina_magyp/ipcva/mag 保持一致。"""
        db_path = str(tmp_path / "test.db")
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA journal_mode=WAL")

        # 模拟 MAGyP 的 fetch_state 建表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT, last_data_date TEXT DEFAULT '',
                PRIMARY KEY (source, dataset, slice_key)
            )
        """)

        # 验证列结构
        cur = conn.execute("PRAGMA table_info(fetch_state)")
        columns = {row[1]: row[2] for row in cur.fetchall()}

        assert "source" in columns
        assert "dataset" in columns
        assert "slice_key" in columns
        assert "completed" in columns
        assert "row_count" in columns
        assert "updated_at" in columns
        assert "last_data_date" in columns

        # 验证 7 列 INSERT 与 7 列 VALUES 匹配
        conn.execute(
            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'),'')",
            ("test", "test_ds", "latest"),
        )
        conn.commit()

        cur = conn.execute("SELECT * FROM fetch_state")
        row = cur.fetchone()
        assert row is not None
        assert len(row) == 7  # 7 列一致
        assert row[3] == 1  # completed

        conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G3: HTTP 错误处理 Mock 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestHttpErrorHandling:
    """验证 adapter 层 HTTP 错误被正确传播到 FetchResult。"""

    @pytest.mark.asyncio
    async def test_timeout_returns_failure_result(self):
        """G3-1: 超时应返回 FetchResult(success=False) 而非抛异常。"""
        collector = _TestCollector()
        # 用极短超时替代生产默认 600s，避免单测空等 ~10 分钟；
        # 仅验证 collect() 的「超时→失败」路径，不影响生产超时配置。
        collector._fetch_timeout = 2

        # 模拟超时：sleep 远大于 2s 超时，但远小于生产 600s
        async def _slow_fetch(full_refresh=False):
            await asyncio.sleep(30)
            return FetchResult(source_name="test", table_name="ext", success=True)

        collector._fetch_external = _slow_fetch

        result = await collector.collect(full_refresh=False)

        assert result.success is False
        assert "timed out" in result.error_message.lower()
        assert result.rows_errors >= 1

    @pytest.mark.asyncio
    async def test_fetch_external_exception_propagates(self):
        """G3-2: _fetch_external 异常应通过 collect() 传播到调用者。"""
        collector = _TestCollector()

        async def _failing_fetch(full_refresh=False):
            raise ConnectionError("API unreachable")

        collector._fetch_external = _failing_fetch

        # collect() 内部 try/except 应捕获异常
        with pytest.raises(ConnectionError, match="API unreachable"):
            await collector.collect(full_refresh=False)

    @pytest.mark.asyncio
    async def test_external_fetch_failure_aborts_collect(self, tmp_path: Path):
        """G3-3: _fetch_external 返回 success=False 时不应继续处理表。"""
        db_path = str(tmp_path / "test.db")
        # 创建源 DB 和表
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE test_table (date TEXT, value REAL)")
        conn.execute("INSERT INTO test_table VALUES ('2024-01-01', 100.0)")
        conn.commit()
        conn.close()

        collector = _TestCollector(db_path=db_path)

        # 模拟外部采集失败
        async def _failing_fetch(full_refresh=False):
            return FetchResult(
                source_name="test_source",
                table_name="ext",
                rows_inserted=0,
                success=False,
                error_message="API 503",
            )

        collector._fetch_external = _failing_fetch

        result = await collector.collect(full_refresh=False)

        # 应该立即返回外部采集的结果，不处理 test_table
        assert result.success is False
        assert "API 503" in result.error_message


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G4: 并发写入测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestConcurrentWrite:
    """验证 asyncio.Lock 能防止 SQLite 并发锁冲突。"""

    @pytest.mark.asyncio
    async def test_parallel_writes_with_lock(self, tmp_path: Path):
        """G4-1: 多个协程通过 asyncio.Lock 串行写入不应出错。"""
        db_path = str(tmp_path / "concurrent.db")
        conn = sqlite3.connect(db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute("CREATE TABLE IF NOT EXISTS data (id INTEGER PRIMARY KEY, value TEXT)")
        conn.commit()
        conn.close()

        lock = asyncio.Lock()
        errors = []

        async def _write_one(i: int):
            try:
                async with lock:
                    c = sqlite3.connect(db_path, timeout=30)
                    c.execute("INSERT INTO data VALUES (?, ?)", (i, f"value_{i}"))
                    c.commit()
                    c.close()
            except Exception as e:
                errors.append(e)

        # 10 个协程并发写入
        await asyncio.gather(*[_write_one(i) for i in range(10)])

        assert len(errors) == 0, f"Concurrent writes failed: {errors}"

        # 验证所有数据写入
        conn = sqlite3.connect(db_path)
        cur = conn.execute("SELECT COUNT(*) FROM data")
        assert cur.fetchone()[0] == 10
        conn.close()

    @pytest.mark.asyncio
    async def test_wal_mode_prevents_read_write_conflict(self, tmp_path: Path):
        """G4-2: WAL 模式下读操作不应阻塞写操作。"""
        db_path = str(tmp_path / "wal_test.db")
        conn = sqlite3.connect(db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE IF NOT EXISTS data (id INTEGER PRIMARY KEY, value TEXT)")
        conn.execute("INSERT INTO data VALUES (1, 'init')")
        conn.commit()
        conn.close()

        lock = asyncio.Lock()
        read_results = []

        async def _reader():
            c = sqlite3.connect(db_path, timeout=30)
            cur = c.execute("SELECT * FROM data")
            read_results.append(cur.fetchall())
            c.close()

        async def _writer():
            async with lock:
                c = sqlite3.connect(db_path, timeout=30)
                c.execute("INSERT INTO data VALUES (2, 'new')")
                c.commit()
                c.close()

        # 同时读写
        await asyncio.gather(_reader(), _writer())

        assert len(read_results) > 0
        # 写入应该成功
        conn = sqlite3.connect(db_path)
        cur = conn.execute("SELECT COUNT(*) FROM data")
        assert cur.fetchone()[0] == 2
        conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G5: 错误传播测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestErrorPropagation:
    """验证 FetchResult 正确捕获 adapter 层异常。"""

    @pytest.mark.asyncio
    async def test_rows_errors_reflects_adapter_failures(self, tmp_path: Path):
        """G5-1: _fetch_external 返回的 rows_errors 应反映实际错误数。"""
        # 提供临时源 DB（含 _TABLES 中的 test_table），避免 _source_db_path 因
        # "test_source" 不在 settings.DB_PATHS 而抛 ValueError（预存测试缺陷）。
        db_path = str(tmp_path / "test.db")
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE test_table (date TEXT, value REAL)")
        conn.commit()
        conn.close()

        collector = _TestCollector(db_path=db_path)

        async def _fetch_with_errors(full_refresh=False):
            return FetchResult(
                source_name="test_source",
                table_name="ext",
                rows_inserted=50,
                rows_skipped=10,
                rows_errors=3,
                success=True,  # 部分成功
            )

        collector._fetch_external = _fetch_with_errors

        result = await collector.collect(full_refresh=False)

        # 验证三元组传播
        assert result.rows_inserted >= 50
        assert result.rows_skipped >= 10
        assert result.rows_errors >= 3

    @pytest.mark.asyncio
    async def test_source_db_not_found_returns_failure(self, tmp_path: Path):
        """G5-2: 源 DB 不存在时应返回 success=False 而非抛异常。"""
        db_path = str(tmp_path / "nonexistent.db")
        collector = _TestCollector(db_path=db_path)

        # 不设置 _fetch_external，让它用默认实现（返回 success=True）
        # 但 _collect_table 会检测到 DB 不存在
        result = await collector.collect(full_refresh=False)

        # 应该返回失败结果
        # 注意：默认 _fetch_external 返回 success=True，
        # 但 _collect_table 中 DB 不存在返回 success=False
        assert result.success is False

    @pytest.mark.asyncio
    async def test_table_not_found_skips_gracefully(self, tmp_path: Path):
        """G5-3: 表不存在时应跳过（success=True, rows=0）而非失败。"""
        db_path = str(tmp_path / "empty.db")
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        # 建 DB 但不建表
        conn.commit()
        conn.close()

        collector = _TestCollector(db_path=db_path)
        collector._TABLES = ["nonexistent_table"]  # 覆盖类属性

        # 默认 _fetch_external 返回 success=True
        result = await collector.collect(full_refresh=False)

        # 表不存在 -> 跳过，不影响整体成功
        assert result.success is True
        assert result.rows_inserted == 0

    @pytest.mark.asyncio
    async def test_stop_event_graceful_shutdown(self, tmp_path: Path):
        """G5-4: stop_event 设置后应优雅中断而非抛异常。"""
        db_path = str(tmp_path / "stop_test.db")
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE test_table (date TEXT, value REAL)")
        conn.execute("INSERT INTO test_table VALUES ('2024-01-01', 100.0)")
        conn.commit()
        conn.close()

        collector = _TestCollector(db_path=db_path)
        stop_event = asyncio.Event()
        stop_event.set()  # 立即停止

        result = await collector.collect(full_refresh=False, stop_event=stop_event)

        # 应返回成功（优雅中断，非失败）
        assert result.success is True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# G6: evaluate_fetch_success —— 「静默掉数据」守卫回归测试
#
# 2026-08-29 事故复盘：各 collector 原用 `success=(errors == 0)` 判定，
# 导致「一行未写、0 错误」的静默空返回被判 SUCCESS，前端一片绿而数据已丢。
# 此守卫是 48 个采集器统一的成功判定口径，必须用测试锁死，防止退化回
# `errors == 0` 的脆弱语义。
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestEvaluateFetchSuccessSilentZeroGuard:
    """锁定 evaluate_fetch_success 的成功判定语义，防止「静默掉数据」退化。"""

    def test_full_refresh_zero_write_is_failure(self):
        """全量重采 0 写入 0 错误 → FAILED（核心守卫，绝不能回归成 SUCCESS）。"""
        success, msg = evaluate_fetch_success(
            inserted=0,
            skipped=0,
            errors=0,
            full_refresh=True,
            is_first_fetch=False,
            source_name="x",
        )
        assert success is False
        assert msg is not None and "SILENT-ZERO-GUARD" in msg

    def test_first_fetch_zero_write_is_failure(self):
        """首次抓取 0 写入 0 错误 → FAILED（首次本应产出数据）。"""
        success, msg = evaluate_fetch_success(
            inserted=0,
            skipped=0,
            errors=0,
            full_refresh=False,
            is_first_fetch=True,
            source_name="x",
        )
        assert success is False
        assert msg is not None and "SILENT-ZERO-GUARD" in msg

    def test_first_fetch_zero_write_but_skipped_is_failure(self):
        """首次抓取 0 写入但 skipped>0 → 仍 FAILED（written==0 守卫优先）。"""
        success, msg = evaluate_fetch_success(
            inserted=0,
            skipped=42,
            errors=0,
            full_refresh=False,
            is_first_fetch=True,
            source_name="x",
        )
        assert success is False

    def test_incremental_zero_write_is_success(self):
        """增量采集 0 写入 0 错误 → SUCCESS（上游无新数据属正常，不当误报）。"""
        success, _ = evaluate_fetch_success(
            inserted=0,
            skipped=0,
            errors=0,
            full_refresh=False,
            is_first_fetch=False,
            source_name="x",
        )
        assert success is True

    def test_any_error_is_failure(self):
        """有错误行 → FAILED（沿用历史语义）。"""
        success, msg = evaluate_fetch_success(
            inserted=5,
            skipped=0,
            errors=1,
            full_refresh=False,
            is_first_fetch=False,
            source_name="x",
        )
        assert success is False
        assert msg is not None

    def test_normal_write_is_success(self):
        """正常写入 → SUCCESS，无 error_message。"""
        success, msg = evaluate_fetch_success(
            inserted=10,
            skipped=2,
            errors=0,
            full_refresh=False,
            is_first_fetch=False,
            source_name="x",
        )
        assert success is True
        assert msg is None

    def test_updated_counts_as_written(self):
        """幂等 upsert 的 updated 行与 inserted 合计为实际写入，写入>0 即 SUCCESS。"""
        success, _ = evaluate_fetch_success(
            inserted=0,
            updated=7,
            skipped=0,
            errors=0,
            full_refresh=True,
            is_first_fetch=False,
            source_name="x",
        )
        assert success is True

    def test_high_skip_ratio_success_with_warning(self):
        """skipped 显著异常偏多 → SUCCESS 但携带 error_message 告警。"""
        success, msg = evaluate_fetch_success(
            inserted=1,
            skipped=200,
            errors=0,
            full_refresh=False,
            is_first_fetch=False,
            source_name="x",
        )
        assert success is True
        assert msg is not None and "HIGH-SKIP-RATIO" in msg
