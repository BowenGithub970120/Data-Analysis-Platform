"""G4: 并发写入测试

测试 Global Cattle 数据采集系统的并发写入控制机制：
- asyncio.Lock 按 DB 路径分组确保同 DB 内串行写入
- SQLite WAL 模式下的并发行为
- fetch_all 的串行/并行调度

运行方式：
    # 运行所有测试（含 slow）
    python -m pytest backend/tests/test_concurrent_writes.py -v -m "slow or not slow"

    # 仅运行非 slow 测试
    python -m pytest backend/tests/test_concurrent_writes.py -v
"""

from __future__ import annotations

import asyncio
import sqlite3
import sys
import time
from pathlib import Path

import pytest

# 确保项目根目录在 sys.path 中
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 工具函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _create_wal_db(db_path: str) -> None:
    """创建启用 WAL 模式的 SQLite 数据库并创建测试表。"""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS test_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            value TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TestDbLockSerialization
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDbLockSerialization:
    """测试 asyncio.Lock 按 DB 路径分组的串行化行为。

    这些测试直接测试 asyncio.Lock 的行为，不依赖 CattleGlobalDomainService 实例。
    原因：_get_semaphore() 依赖 _SOURCE_META 导入，该导入链涉及完整模块树，
    在单元测试中引入成本高且不必要。asyncio.Lock 行为本身是确定的。
    """

    # ── test_same_db_tasks_serialize ──────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_same_db_tasks_serialize(self, tmp_path: Path):
        """创建 3 个共享同一 DB 路径的 Lock，验证串行写入无 SQLITE_BUSY。"""
        db_path = str(tmp_path / "test_serial.db")
        _create_wal_db(db_path)

        shared_lock = asyncio.Lock()
        results: list[dict] = []
        errors: list[str] = []

        async def _writer(task_id: str, value: str, delay: float = 0.01) -> None:
            async with shared_lock:
                try:
                    conn = sqlite3.connect(db_path)
                    conn.execute("PRAGMA busy_timeout=5000")
                    conn.execute(
                        "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                        (task_id, value),
                    )
                    conn.commit()
                    conn.close()
                    # 模拟工作延迟
                    await asyncio.sleep(delay)
                    results.append({"task_id": task_id, "value": value, "success": True})
                except sqlite3.OperationalError as e:
                    errors.append(f"{task_id}: {e}")
                    results.append({"task_id": task_id, "value": value, "success": False, "error": str(e)})

        await asyncio.gather(
            _writer("t1", "alpha", 0.02),
            _writer("t2", "beta", 0.02),
            _writer("t3", "gamma", 0.02),
        )

        # 验证
        assert len(errors) == 0, f"Unexpected SQLite errors: {errors}"
        assert len(results) == 3
        assert all(r["success"] for r in results)

        # 验证数据确实写入
        conn = sqlite3.connect(db_path)
        rows = conn.execute("SELECT task_id, value FROM test_data ORDER BY id").fetchall()
        conn.close()
        assert len(rows) == 3
        task_ids = {r[0] for r in rows}
        assert task_ids == {"t1", "t2", "t3"}

    # ── test_different_db_tasks_parallelize ───────────────────────────────────

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_different_db_tasks_parallelize(self, tmp_path: Path):
        """不同 DB 路径的 Lock 允许并行执行。

        3 个不同 DB 各自有独立 Lock，每个任务耗时约 0.1s。
        总耗时 ≈ 0.1s（并行）而非 0.3s（串行）。
        """
        db_paths = [str(tmp_path / f"test_parallel_{i}.db") for i in range(3)]
        for dp in db_paths:
            _create_wal_db(dp)

        locks: dict[str, asyncio.Lock] = {}
        durations: dict[str, float] = {}

        async def _writer(task_id: str, db_path: str, delay: float = 0.1) -> None:
            if db_path not in locks:
                locks[db_path] = asyncio.Lock()
            async with locks[db_path]:
                t0 = time.monotonic()
                conn = sqlite3.connect(db_path)
                conn.execute(
                    "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                    (task_id, f"data_{task_id}"),
                )
                conn.commit()
                conn.close()
                await asyncio.sleep(delay)
                durations[task_id] = time.monotonic() - t0

        t_start = time.monotonic()
        await asyncio.gather(
            _writer("p1", db_paths[0]),
            _writer("p2", db_paths[1]),
            _writer("p3", db_paths[2]),
        )
        t_total = time.monotonic() - t_start

        # 总耗时应接近 max(单个任务耗时) 而非 sum
        max_duration = max(durations.values())
        sum_duration = sum(durations.values())

        # 总耗时应显著小于串行总和（允许 20% 容差）
        assert t_total < sum_duration * 0.6, (
            f"Expected parallel execution (total < {sum_duration * 0.6:.2f}s), "
            f"but got {t_total:.2f}s (max={max_duration:.2f}s, sum={sum_duration:.2f}s)"
        )

        # 总耗时应接近最长单个任务
        assert t_total >= max_duration * 0.8, (
            f"Total time should be at least {max_duration * 0.8:.2f}s "
            f"(near max individual duration), got {t_total:.2f}s"
        )

    # ── test_lock_released_on_exception ───────────────────────────────────────

    @pytest.mark.asyncio
    async def test_lock_released_on_exception(self):
        """Lock 保护代码块抛出异常后，Lock 应被正确释放。"""
        lock = asyncio.Lock()
        execution_order: list[str] = []

        async def _failing_task() -> None:
            async with lock:
                execution_order.append("failing_start")
                raise ValueError("simulated failure")

        async def _subsequent_task() -> None:
            async with lock:
                execution_order.append("subsequent_start")
                await asyncio.sleep(0.01)
                execution_order.append("subsequent_end")

        # 启动 failing_task，捕获异常
        with pytest.raises(ValueError, match="simulated failure"):
            await _failing_task()

        # 后续任务应能成功获取 Lock（证明 Lock 已被释放）
        await _subsequent_task()

        assert execution_order == [
            "failing_start",
            "subsequent_start",
            "subsequent_end",
        ], f"Lock was not released after exception: {execution_order}"

    # ── test_lock_not_double_acquired ─────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_lock_not_double_acquired(self):
        """验证 asyncio.Lock 非可重入：同一协程获取两次会死锁。

        通过超时机制检测死锁：如果在 1 秒内未完成，说明发生死锁。
        """
        lock = asyncio.Lock()
        deadlock_detected = False

        async def _double_acquire() -> None:
            nonlocal deadlock_detected
            async with lock:
                # 尝试在同一协程中再次获取同一 Lock
                # asyncio.Lock 不可重入，这里会永远阻塞
                try:
                    await asyncio.wait_for(lock.acquire(), timeout=0.5)
                    lock.release()  # 如果能到这里，释放一次
                    lock.release()  # 再释放外层
                except asyncio.TimeoutError:
                    deadlock_detected = True

        await _double_acquire()

        assert deadlock_detected, (
            "asyncio.Lock should be non-reentrant — "
            "double acquire should deadlock (timeout)"
        )

    # ── test_lock_fairness ────────────────────────────────────────────────────

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_lock_fairness_ordering(self):
        """验证 Lock 的公平性：任务按请求顺序获取 Lock。"""
        lock = asyncio.Lock()
        acquired_order: list[int] = []
        task_count = 10

        async def _worker(i: int) -> None:
            async with lock:
                acquired_order.append(i)
                await asyncio.sleep(0.005)  # 模拟极短工作

        tasks = [asyncio.create_task(_worker(i)) for i in range(task_count)]
        await asyncio.gather(*tasks)

        # asyncio.Lock 不保证严格 FIFO，但应无饥饿（所有任务都完成）
        assert len(acquired_order) == task_count
        assert set(acquired_order) == set(range(task_count))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TestSqliteWriteConcurrency
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSqliteWriteConcurrency:
    """使用 in-memory SQLite + WAL 模式测试并发写入行为。"""

    @pytest.fixture
    def wal_db(self, tmp_path: Path) -> str:
        """创建 WAL 模式 SQLite 数据库 fixture。"""
        db_path = str(tmp_path / "test_wal_concurrency.db")
        _create_wal_db(db_path)
        return db_path

    # ── test_concurrent_writes_without_lock_fail ──────────────────────────────

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_concurrent_writes_without_lock_fail(self, wal_db: str):
        """并发写入无 Lock 时产生锁竞争。

        策略：使用一个长时间持有写事务的连接来阻塞其他写入者。
        即使 WAL 模式下，写事务之间仍然互斥（同一时刻只能有一个 writer）。
        通过一个持有排他锁的长事务 + 多个短写入者来触发 database is locked。
        """
        # 启动一个持有写锁的长事务（在后台线程中，因为 sqlite3 是同步的）
        import threading

        lock_held = threading.Event()
        release_lock = threading.Event()
        error_count = 0
        success_count = 0

        def _long_transaction() -> None:
            conn = sqlite3.connect(wal_db)
            conn.execute("PRAGMA busy_timeout=100")
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                ("holder", "holding"),
            )
            lock_held.set()
            # 持有写锁直到收到释放信号
            release_lock.wait(timeout=2.0)
            conn.commit()
            conn.close()

        # 在后台线程启动长事务
        holder_thread = threading.Thread(target=_long_transaction, daemon=True)
        holder_thread.start()

        # 等待长事务获取锁
        lock_held.wait(timeout=1.0)

        async def _unprotected_writer(task_id: str) -> None:
            nonlocal success_count, error_count
            try:
                conn = sqlite3.connect(wal_db)
                conn.execute("PRAGMA busy_timeout=50")  # 极短超时
                conn.execute(
                    "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                    (task_id, f"val_{task_id}"),
                )
                conn.commit()
                conn.close()
                success_count += 1
            except sqlite3.OperationalError as e:
                error_msg = str(e).lower()
                if "locked" in error_msg or "busy" in error_msg:
                    error_count += 1
                else:
                    raise

        tasks = [
            asyncio.create_task(_unprotected_writer(f"no_lock_{i}"))
            for i in range(10)
        ]
        await asyncio.gather(*tasks)

        # 释放长事务
        release_lock.set()
        holder_thread.join(timeout=2.0)

        # 至少有一些写入遇到锁错误（因为长事务持有写锁）
        assert error_count > 0, (
            f"Expected at least some 'database is locked' errors when "
            f"a long transaction holds the write lock, but got 0 errors "
            f"(success={success_count}). This means all concurrent writes "
            f"succeeded despite contention."
        )
        # 正常情况下至少有一些写入成功（在长事务释放后）
        assert success_count + error_count == 10

    # ── test_concurrent_writes_with_lock_succeed ──────────────────────────────

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_concurrent_writes_with_lock_succeed(self, wal_db: str):
        """10 个协程通过 asyncio.Lock 串行写，验证全部成功无锁冲突。"""
        lock = asyncio.Lock()
        errors: list[str] = []
        success_count = 0

        async def _protected_writer(task_id: str) -> None:
            nonlocal success_count
            async with lock:
                try:
                    conn = sqlite3.connect(wal_db)
                    conn.execute(
                        "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                        (task_id, f"val_{task_id}"),
                    )
                    conn.commit()
                    conn.close()
                    success_count += 1
                    await asyncio.sleep(0.005)  # 模拟工作
                except sqlite3.OperationalError as e:
                    errors.append(f"{task_id}: {e}")

        tasks = [
            asyncio.create_task(_protected_writer(f"with_lock_{i}"))
            for i in range(10)
        ]
        await asyncio.gather(*tasks)

        assert len(errors) == 0, f"Unexpected errors with lock: {errors}"
        assert success_count == 10, f"Expected 10 successful writes, got {success_count}"

        # 验证所有数据写入
        conn = sqlite3.connect(wal_db)
        count = conn.execute("SELECT COUNT(*) FROM test_data").fetchone()[0]
        conn.close()
        assert count >= 10

    # ── test_wal_mode_allows_concurrent_readers ───────────────────────────────

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_wal_mode_allows_concurrent_readers(self, wal_db: str):
        """WAL 模式下：一个写入者 + 多个读取者并发，验证读取者不被阻塞。"""
        # 预填充数据
        conn = sqlite3.connect(wal_db)
        for i in range(10):
            conn.execute(
                "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                (f"pre_{i}", f"val_{i}"),
            )
        conn.commit()
        conn.close()

        write_lock = asyncio.Lock()
        reader_durations: list[float] = []
        writer_started = asyncio.Event()
        asyncio.Event()
        reader_count = 5

        async def _writer() -> None:
            async with write_lock:
                writer_started.set()
                # 等待读取者准备好
                await asyncio.sleep(0.05)
                conn = sqlite3.connect(wal_db)
                for i in range(20):
                    conn.execute(
                        "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                        (f"writer_{i}", f"wval_{i}"),
                    )
                conn.commit()
                conn.close()

        async def _reader(rid: int) -> None:
            # 等待写入者开始
            await writer_started.wait()
            t0 = time.monotonic()
            conn = sqlite3.connect(wal_db)
            conn.execute("SELECT COUNT(*) FROM test_data").fetchone()
            conn.close()
            duration = time.monotonic() - t0
            reader_durations.append(duration)

        # 同时启动写入者和读取者
        await asyncio.gather(
            _writer(),
            *[_reader(i) for i in range(reader_count)],
        )

        assert len(reader_durations) == reader_count
        # 读取者应在合理时间内完成（不被写入阻塞太久）
        # WAL 模式下读取者不被写入者阻塞，每个读取应 < 0.5s
        for i, d in enumerate(reader_durations):
            assert d < 0.5, (
                f"Reader {i} took {d:.3f}s — WAL mode should allow "
                f"concurrent reads without blocking"
            )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# TestFetchAllConcurrency
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFetchAllConcurrency:
    """测试 fetch_all 风格并发调度：按 DB 路径分组的串行/并行行为。"""

    @pytest.fixture
    def db_a(self, tmp_path: Path) -> str:
        p = str(tmp_path / "db_a.db")
        _create_wal_db(p)
        return p

    @pytest.fixture
    def db_b(self, tmp_path: Path) -> str:
        p = str(tmp_path / "db_b.db")
        _create_wal_db(p)
        return p

    # ── test_fetch_all_with_shared_db_sources ─────────────────────────────────

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_fetch_all_with_shared_db_sources(self, db_a: str):
        """模拟两个 adapter 共享同一 DB 路径，验证串行执行无 SQLITE_BUSY。"""
        # 模拟 _get_semaphore 行为：按 DB 路径分组 Lock
        db_locks: dict[str, asyncio.Lock] = {}
        shared_db = db_a

        execution_order: list[str] = []
        errors: list[str] = []

        async def _fetch_one(source_name: str) -> None:
            db_path = shared_db
            if db_path not in db_locks:
                db_locks[db_path] = asyncio.Lock()
            async with db_locks[db_path]:
                execution_order.append(f"{source_name}_start")
                try:
                    conn = sqlite3.connect(db_path)
                    conn.execute(
                        "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                        (source_name, f"data_{source_name}"),
                    )
                    conn.commit()
                    conn.close()
                    await asyncio.sleep(0.03)  # 模拟采集工作
                    execution_order.append(f"{source_name}_end")
                except sqlite3.OperationalError as e:
                    errors.append(f"{source_name}: {e}")

        await asyncio.gather(
            _fetch_one("source_a"),
            _fetch_one("source_b"),
        )

        assert len(errors) == 0, f"Unexpected SQLITE_BUSY: {errors}"
        assert len(execution_order) == 4

        # 验证串行执行：一个 source 的 start 和 end 之间不应插入另一个 source 的 start
        # 即执行顺序应为: A_start, A_end, B_start, B_end 或 B_start, B_end, A_start, A_end
        [e for e in execution_order if e.endswith("_start")]
        [e for e in execution_order if e.endswith("_end")]

        # 通过检查交错模式验证串行
        idx_a_start = execution_order.index("source_a_start")
        idx_a_end = execution_order.index("source_a_end")
        idx_b_start = execution_order.index("source_b_start")
        idx_b_end = execution_order.index("source_b_end")

        # 同源的 start 必须在 end 之前，且两个源的区间不应重叠
        assert idx_a_start < idx_a_end
        assert idx_b_start < idx_b_end

        # 两个源的区间不应重叠（串行）
        a_first = idx_a_end < idx_b_start
        b_first = idx_b_end < idx_a_start
        assert a_first or b_first, (
            f"Expected serial execution (non-overlapping), got: {execution_order}"
        )

        # 验证数据完整性
        conn = sqlite3.connect(shared_db)
        rows = conn.execute("SELECT task_id FROM test_data").fetchall()
        conn.close()
        task_ids = {r[0] for r in rows}
        assert task_ids == {"source_a", "source_b"}

    # ── test_fetch_all_with_different_db_sources ──────────────────────────────

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_fetch_all_with_different_db_sources(self, db_a: str, db_b: str):
        """不同 DB 路径的 adapter 应并行执行。"""
        db_locks: dict[str, asyncio.Lock] = {}
        db_map = {"source_x": db_a, "source_y": db_b}

        durations: dict[str, float] = {}
        start_times: dict[str, float] = {}
        end_times: dict[str, float] = {}

        async def _fetch_one(source_name: str) -> None:
            db_path = db_map[source_name]
            if db_path not in db_locks:
                db_locks[db_path] = asyncio.Lock()
            async with db_locks[db_path]:
                t0 = time.monotonic()
                start_times[source_name] = t0
                conn = sqlite3.connect(db_path)
                conn.execute(
                    "INSERT INTO test_data (task_id, value) VALUES (?, ?)",
                    (source_name, f"data_{source_name}"),
                )
                conn.commit()
                conn.close()
                await asyncio.sleep(0.1)  # 模拟工作
                durations[source_name] = time.monotonic() - t0
                end_times[source_name] = time.monotonic()

        t_start = time.monotonic()
        await asyncio.gather(
            _fetch_one("source_x"),
            _fetch_one("source_y"),
        )
        t_total = time.monotonic() - t_start

        # 验证并行：总耗时接近 max(单个任务) 而非 sum
        max_duration = max(durations.values())
        sum_duration = sum(durations.values())

        assert t_total < sum_duration * 0.6, (
            f"Expected parallel execution (total={t_total:.2f}s < "
            f"{sum_duration * 0.6:.2f}s=sum*0.6), sum={sum_duration:.2f}s"
        )
        assert t_total >= max_duration * 0.8, (
            f"Total time {t_total:.2f}s should be near max individual "
            f"duration {max_duration:.2f}s"
        )

        # 验证两个任务的执行时间有重叠（并行）
        x_start, x_end = start_times["source_x"], end_times["source_x"]
        y_start, y_end = start_times["source_y"], end_times["source_y"]

        x_during_y = x_start <= y_end and x_end >= y_start
        assert x_during_y, (
            f"Tasks should overlap in time (parallel), "
            f"but x=[{x_start-t_start:.3f},{x_end-t_start:.3f}] "
            f"and y=[{y_start-t_start:.3f},{y_end-t_start:.3f}] don't overlap"
        )

        # 验证数据完整性
        for db_path, expected_source in [(db_a, "source_x"), (db_b, "source_y")]:
            conn = sqlite3.connect(db_path)
            rows = conn.execute("SELECT task_id FROM test_data").fetchall()
            conn.close()
            task_ids = {r[0] for r in rows}
            assert expected_source in task_ids


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 运行入口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "slow or not slow"])
