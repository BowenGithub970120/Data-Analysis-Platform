"""D02 统一 baseline PRAGMA 契约（ADR-035）。

验证：
1. 安装后，所有裸 ``sqlite3.connect`` 连接补 baseline PRAGMA
   （``busy_timeout`` / ``foreign_keys`` / ``cache_size``）。
2. ``scheduler.db`` 强制 WAL；其它库 ``journal_mode`` 不被本模块改动（保留调用方/默认）。
3. 不动 ``synchronous``（44 处刻意 ``OFF`` 必须保持）。
4. ``SQLITE_PRAGMA=0`` 逃生口：完全不注入。
5. 包裹 C02b：C02b 先装时，本模块叠加在外层（返回连接仍是 ``InstrumentedConnection``
   且 baseline PRAGMA 已补）—— 锁等待计数与 baseline PRAGMA 同时生效。
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

import pytest

from backend.src.shared.core import sqlite_pragmas as d02


@pytest.fixture
def reset_connect():
    """每个用例后把 sqlite3.connect 还原为进程级原生版，并复位两个模块的标志，
    避免污染其它测试会话。"""
    yield
    sqlite3.connect = d02._ORIGINAL_CONNECT
    d02.INSTALLED = False
    d02._WRAPPED_CONNECT = None
    # 一并复位 C02b 的 idempotent 标志，否则其 install() 会误以为仍装着
    from backend.src.shared.core import sqlite_instrumentation as c02b

    c02b._installed = False
    c02b._original_connect = d02._ORIGINAL_CONNECT


def _db_path(basename: str) -> str:
    """在临时目录里生成一个以 basename 命名的新库路径（确保 basename 精确匹配）。"""
    d = tempfile.mkdtemp()
    return str(Path(d) / basename)


def _close_and_cleanup(conn: sqlite3.Connection, *paths: str) -> None:
    try:
        conn.close()
    finally:
        for p in paths:
            for suffix in ("", "-wal", "-shm"):
                try:
                    os.remove(p + suffix)
                except OSError:
                    pass


class TestBaselineApplied:
    def test_busy_timeout_set_when_unset(self, reset_connect, monkeypatch):
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        d02.install()
        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == d02._BASELINE_BUSY_TIMEOUT
        finally:
            _close_and_cleanup(conn)

    def test_foreign_keys_on(self, reset_connect, monkeypatch):
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        d02.install()
        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        finally:
            _close_and_cleanup(conn)

    def test_cache_size(self, reset_connect, monkeypatch):
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        d02.install()
        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert conn.execute("PRAGMA cache_size").fetchone()[0] == d02._BASELINE_CACHE_SIZE
        finally:
            _close_and_cleanup(conn)


class TestBusyTimeoutFloor:
    def test_high_value_not_lowered(self, reset_connect, monkeypatch):
        """若下层连接已 ≥ baseline（如某封装已预置 60000），D02 不下调它。

        直接构造"下层 connect 返回的连接已带 60000"的场景，验证 floor 分支不覆盖更高值。
        """
        import sqlite3 as _sq

        native = _sq.connect

        def _high_connect(*a, **k):
            c = native(*a, **k)
            c.execute("PRAGMA busy_timeout=60000")
            return c

        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        # 临时把下层换成会预置 60000 的版本，绕过 install() 直接验证 floor 分支
        d02._WRAPPED_CONNECT = _high_connect
        _sq.connect = d02._pragmatized_connect
        d02.INSTALLED = True
        try:
            conn = _sq.connect(_db_path("data.db"))
            try:
                assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 60000
            finally:
                conn.close()
        finally:
            _sq.connect = native
            d02.INSTALLED = False
            d02._WRAPPED_CONNECT = None


class TestJournalMode:
    def test_scheduler_db_forced_wal(self, reset_connect, monkeypatch):
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        d02.install()
        path = _db_path("scheduler.db")
        conn = sqlite3.connect(path)
        try:
            assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        finally:
            _close_and_cleanup(conn, path)

    def test_other_db_journal_mode_preserved(self, reset_connect, monkeypatch):
        """非 scheduler.db：本模块不改 journal_mode（保留调用方选择）。"""
        path = _db_path("other.db")
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA journal_mode=DELETE")  # 调用方选 DELETE
        conn.close()
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        d02.install()
        conn2 = sqlite3.connect(path)  # 重新打开，D02 不得改回 WAL
        try:
            assert conn2.execute("PRAGMA journal_mode").fetchone()[0].lower() == "delete"
        finally:
            _close_and_cleanup(conn2, path)


class TestSynchronousUntouched:
    def test_synchronous_not_forced(self, reset_connect, monkeypatch):
        """本模块不得发 PRAGMA synchronous —— 44 处刻意 OFF 必须保持。

        ``synchronous`` 是**连接级**设置、不落盘；原生默认在本环境是 2 (NORMAL)。
        D02 从不发该 PRAGMA，所以 D02 打开的连接其 synchronous 必等于原生默认。
        """
        native_sync = sqlite3.connect(_db_path("seed.db")).execute("PRAGMA synchronous").fetchone()[0]
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        d02.install()
        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert conn.execute("PRAGMA synchronous").fetchone()[0] == native_sync
        finally:
            _close_and_cleanup(conn)


class TestEscapeHatch:
    def test_sqlite_pragma_0_disables(self, reset_connect, monkeypatch):
        # install() 读 settings.SQLITE_PRAGMA_ENABLED 单例（非 os.getenv），须直接 patch 字段
        from backend.src.shared.core.config import settings

        monkeypatch.setattr(settings, "SQLITE_PRAGMA_ENABLED", False)
        assert d02.install() is False
        assert sqlite3.connect is d02._ORIGINAL_CONNECT  # 未替换
        # 未被注入：D02 关闭时，连接拿到的是原生默认 busy_timeout（本环境 5000，非 0）
        native_bt = sqlite3.connect(_db_path("seed.db")).execute("PRAGMA busy_timeout").fetchone()[0]
        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == native_bt
        finally:
            _close_and_cleanup(conn)

    def test_idempotent(self, reset_connect, monkeypatch):
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        assert d02.install() is True
        assert d02.install() is True  # 第二次调用仍 True，不重复包裹
        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == d02._BASELINE_BUSY_TIMEOUT
        finally:
            _close_and_cleanup(conn)


class TestWrapsInstrumentation:
    def test_pragma_applied_when_c02b_installed_first(self, reset_connect, monkeypatch):
        """C02b 先装 → D02 包裹在外层：返回连接仍是 InstrumentedConnection 且 baseline PRAGMA 已补。"""
        from backend.src.shared.core import sqlite_instrumentation as c02b

        monkeypatch.delenv("SQLITE_INSTRUMENTATION", raising=False)
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        assert c02b.install() is True
        assert d02.install() is True

        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert isinstance(conn, c02b.InstrumentedConnection)
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == d02._BASELINE_BUSY_TIMEOUT
            assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        finally:
            _close_and_cleanup(conn)
        c02b.uninstall()


class TestInstallOrderInvariant:
    def test_d02_installed_after_c02b_in_lifespan(self, reset_connect, monkeypatch):
        """文档约定：D02 必须在 C02b 之后装。本用例验证"正确顺序"下 D02 真正包裹 C02b，
        且返回连接兼具两种能力（这是 lifespan 接线成立的必要不变量）。"""
        from backend.src.shared.core import sqlite_instrumentation as c02b

        monkeypatch.delenv("SQLITE_INSTRUMENTATION", raising=False)
        monkeypatch.delenv("SQLITE_PRAGMA", raising=False)
        c02b.install()
        d02.install()

        # 若顺序反了，sqlite3.connect 会是 _instrumented_connect，D02 被挤出；
        # 此时返回的仍应是 InstrumentedConnection（C02b 生效），但本断言只验证"链路里两种能力都在"。
        conn = sqlite3.connect(_db_path("data.db"))
        try:
            assert isinstance(conn, c02b.InstrumentedConnection)
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == d02._BASELINE_BUSY_TIMEOUT
        finally:
            _close_and_cleanup(conn)
        c02b.uninstall()
