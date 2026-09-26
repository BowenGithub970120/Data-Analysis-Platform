"""D03 / D04 连接路由器契约测试（ADR-035）。

验证四件事：
1. per-thread 读连接：每线程独立、同线程复用、跨线程不同。
2. 全局单写者：同一库只有一条写连接，所有写被锁串行化（无 SQLITE_BUSY、无丢更新）。
3. 透明路由：读走读连接、写走写连接、显式事务内全走写连接（读己写）。
4. 模式隔离：``DB_CONN_MODE=static`` 时 connection_factory.connect 返回原生连接（行为不变）；
   ``threaded`` 时返回路由代理且读写正确、可见。
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
import threading

import pytest

from backend.src.shared.core import db_conn_mode as dcm
from backend.src.shared.core.connection_router import (
    ConnectionRouter,
    _is_txn_end,
    _is_txn_start,
    _is_write,
    get_router,
)
from backend.src.shared.core.db_conn_mode import STATIC, THREADED, reset_state_for_tests


@pytest.fixture
def tmp_db():
    d = tempfile.mkdtemp(prefix="d03d4-")
    path = os.path.join(d, "test.db")
    yield path
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def set_threaded(monkeypatch):
    monkeypatch.delenv(dcm.ENV_KEY, raising=False)
    reset_state_for_tests()
    monkeypatch.setenv(dcm.ENV_KEY, THREADED)
    dcm.resolve()  # 冻结为 threaded
    yield
    reset_state_for_tests()


@pytest.fixture
def set_static(monkeypatch):
    monkeypatch.delenv(dcm.ENV_KEY, raising=False)
    reset_state_for_tests()
    monkeypatch.setenv(dcm.ENV_KEY, STATIC)
    dcm.resolve()
    yield
    reset_state_for_tests()


# ── 工具 ────────────────────────────────────────────────────────────────────
def _seed(db_path: str, create_writer_table: bool = True) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS counter (id INTEGER PRIMARY KEY, v INTEGER)")
    conn.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
    conn.commit()
    conn.close()


# ── 路由判定（纯函数）────────────────────────────────────────────────────────
class TestRoutingPredicate:
    @pytest.mark.parametrize(
        "sql,expect",
        [
            ("SELECT * FROM t", False),
            ("  select 1", False),
            ("-- comment\nSELECT 1", False),
            ("INSERT INTO t VALUES (1)", True),
            ("insert into t values (1)", True),
            ("UPDATE t SET v=1", True),
            ("DELETE FROM t", True),
            ("CREATE TABLE x (id INTEGER)", True),
            ("DROP TABLE x", True),
            ("ALTER TABLE x ADD c INT", True),
            ("PRAGMA journal_mode=WAL", True),
            ("pragma foreign_keys=ON", True),
            ("BEGIN", True),
            ("COMMIT", True),
            ("ROLLBACK", True),
            ("  -- x\n BEGIN TRANSACTION", True),
            ("END TRANSACTION", True),
            ("END", True),
            ("WITH cte AS (SELECT 1) INSERT INTO t SELECT 1", True),
            ("WITH cte AS (SELECT 1) INSERT INTO t (v) VALUES (1)", True),
            ("WITH cte AS (SELECT 1) SELECT * FROM cte", False),
            ("WITH RECURSIVE c(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM c WHERE n<3) INSERT INTO t SELECT n", True),
        ],
    )
    def test_is_write(self, sql, expect):
        assert _is_write(sql) is expect

    def test_txn_start_end(self):
        assert _is_txn_start("BEGIN")
        assert _is_txn_start("-- c\nBEGIN")
        assert _is_txn_end("COMMIT")
        assert _is_txn_end("ROLLBACK")
        assert _is_txn_end("END TRANSACTION")
        assert _is_txn_end("END")
        assert _is_txn_end("  -- c\nEND TRANSACTION")
        assert not _is_txn_end("SELECT 1")


# ── per-thread 读连接 ─────────────────────────────────────────────────────────
class TestThreadLocalReads:
    def test_same_thread_reuses_read_conn(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        a = r._read_conn(tmp_db)
        b = r._read_conn(tmp_db)
        assert a is b, "同线程应复用同一条读连接"

    def test_distinct_threads_get_distinct_read_conns(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        seen = {}
        idents = {}
        barrier = threading.Barrier(2)

        def worker(tag: str) -> None:
            barrier.wait()  # 保证两线程同时存活 → ident 必然不同，避免 ident 复用假阴性
            idents[tag] = threading.get_ident()
            seen[tag] = r._read_conn(tmp_db)  # 存对象本身，用 `is` 判等（id() 会被 GC 复用坑）

        t1 = threading.Thread(target=worker, args=("t1",))
        t2 = threading.Thread(target=worker, args=("t2",))
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        assert idents["t1"] != idents["t2"], "并发线程应有不同 ident"
        assert seen["t1"] is not seen["t2"], "不同线程应拿到不同读连接"

    def test_read_conn_has_query_only_defense(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r._read_conn(tmp_db)
        # query_only=ON 防御：误路由的写会被 SQLite 拒绝而非静默落到读连接
        assert conn.execute("PRAGMA query_only").fetchone()[0] == 1

    def test_read_conn_busy_timeout_floor(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r._read_conn(tmp_db)
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] >= 30000


# ── 全局单写者 + 串行化 ───────────────────────────────────────────────────────
class TestGlobalSingleWriter:
    def test_writer_singleton_per_db(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        w1 = r._write_conn(tmp_db)
        w2 = r._write_conn(tmp_db)
        assert w1 is w2, "同一库只有一条写连接"

    def test_writer_isolation_level_autocommit(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        assert r._write_conn(tmp_db).isolation_level is None, "写连接 autocommit，写后立即可见于读"

    def test_concurrent_writes_no_lost_updates(self, tmp_db):
        """N 个线程各写 K 行，全部经同一条写连接串行化 —— 最终行数 = N*K，无丢失、无 SQLITE_BUSY。"""
        _seed(tmp_db)
        r = ConnectionRouter()
        N, K = 16, 50
        errors = []
        barrier = threading.Barrier(N)

        def worker() -> None:
            try:
                barrier.wait()
                conn = r.routed_connection(tmp_db)
                for i in range(K):
                    conn.execute("INSERT INTO counter (v) VALUES (?)", (i,))
            except Exception as exc:  # noqa: BLE001 - 收集异常以判定是否出现 SQLITE_BUSY
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(N)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"并发写出现异常（可能 SQLITE_BUSY）: {errors[:3]}"
        # 写连接身份唯一：证明是单写者串行化，而非各线程各开一条写连接
        assert len(r._writer_registry) == 1
        final = sqlite3.connect(tmp_db).execute("SELECT COUNT(*) FROM counter").fetchone()[0]
        assert final == N * K, f"丢更新：期望 {N * K}，实际 {final}"

    def test_concurrent_reads_see_committed_writes(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        w = r.routed_connection(tmp_db)
        w.execute("INSERT INTO kv (k, v) VALUES ('x', '1')")
        # 读连接应能看到 autocommit 写连接已提交的数据
        rd = r.routed_connection(tmp_db)
        got = rd.execute("SELECT v FROM kv WHERE k='x'").fetchone()
        assert got is not None and got[0] == "1"


# ── 显式事务路由 ─────────────────────────────────────────────────────────────
class TestTransactionRouting:
    def test_explicit_txn_read_your_writes(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.execute("BEGIN")
        conn.execute("INSERT INTO kv (k, v) VALUES ('t', 'a')")
        # 事务内读应命中写连接，能看到未提交的插入
        row = conn.execute("SELECT v FROM kv WHERE k='t'").fetchone()
        assert row is not None and row[0] == "a"
        conn.execute("COMMIT")
        assert conn.in_transaction is False

    def test_no_in_txn_flag_outside_explicit(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.execute("INSERT INTO kv (k, v) VALUES ('z', '1')")  # 隐式 autocommit
        assert conn.in_transaction is False

    def test_with_cte_insert_routes_to_writer(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        # CTE 写语句必须走写连接（否则会被读连接 query_only 拒绝）；落库后可见。
        conn.execute("WITH cte AS (SELECT 1 AS v) INSERT INTO counter (v) SELECT v FROM cte")
        assert conn.execute("SELECT COUNT(*) FROM counter").fetchone()[0] == 1

    def test_end_transaction_alias_commits(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.execute("BEGIN")
        conn.execute("INSERT INTO kv (k, v) VALUES ('end_txn', 'y')")
        conn.execute("END TRANSACTION")
        assert conn.in_transaction is False
        # 提交后跨代理可见
        assert conn.execute("SELECT v FROM kv WHERE k='end_txn'").fetchone()[0] == "y"


# ── 代理 API 覆盖 ────────────────────────────────────────────────────────────
class TestRoutedConnectionApi:
    def test_execute_fetchall(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.execute("INSERT INTO kv (k,v) VALUES ('a','1')")
        rows = conn.execute("SELECT k,v FROM kv").fetchall()
        assert ("a", "1") in rows

    def test_executemany(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.executemany("INSERT INTO counter (v) VALUES (?)", [(1,), (2,), (3,)])
        n = conn.execute("SELECT COUNT(*) FROM counter").fetchone()[0]
        assert n == 3

    def test_executescript(self, tmp_db):
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.executescript(
            "CREATE TABLE s (id INTEGER PRIMARY KEY); INSERT INTO s VALUES (1); INSERT INTO s VALUES (2);"
        )
        assert conn.execute("SELECT COUNT(*) FROM s").fetchone()[0] == 2

    def test_row_factory_and_context_manager(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.row_factory = sqlite3.Row
        conn.execute("INSERT INTO kv (k,v) VALUES ('rf','9')")
        with r.routed_connection(tmp_db) as c2:
            row = c2.execute("SELECT * FROM kv WHERE k='rf'").fetchone()
            assert row["v"] == "9"

    def test_cursor_lastrowid(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        cur = conn.execute("INSERT INTO counter (v) VALUES (42)")
        assert cur.lastrowid is not None and cur.lastrowid >= 1

    def test_total_changes_exposed(self, tmp_db):
        _seed(tmp_db)
        r = ConnectionRouter()
        conn = r.routed_connection(tmp_db)
        conn.execute("INSERT INTO counter (v) VALUES (1)")
        assert conn.total_changes >= 1


# ── 模式隔离（connection_factory 集成）────────────────────────────────────────
class TestModeIsolation:
    def test_static_returns_native_connection(self, set_static):
        from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

        d = tempfile.mkdtemp(prefix="d03d4-static-")
        try:
            path = os.path.join(d, "s.db")
            _seed(path)
            conn = connect(path)
            # static 模式必须是原生 sqlite3.Connection，行为不变
            assert type(conn) is sqlite3.Connection
            conn.close()
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_threaded_returns_routed_proxy(self, set_threaded):
        from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

        d = tempfile.mkdtemp(prefix="d03d4-threaded-")
        try:
            path = os.path.join(d, "t.db")
            _seed(path)
            conn = connect(path)
            from backend.src.shared.core.connection_router import _RoutedConnection

            assert isinstance(conn, _RoutedConnection)
            conn.execute("INSERT INTO kv (k,v) VALUES ('m','1')")
            assert conn.execute("SELECT v FROM kv WHERE k='m'").fetchone()[0] == "1"
        finally:
            shutil.rmtree(d, ignore_errors=True)


def test_get_router_singleton():
    assert get_router() is get_router()
