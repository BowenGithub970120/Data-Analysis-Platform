"""D03 / D04 连接路由器（ADR-035）：per-thread 读连接 + 全局单写者。

## 这个模块解决什么

ADR-035 的连接模型改造在两件事上把"现状"变安全：

1. **per-thread 读连接**：每个线程拿自己独立的读连接，互不踩对方的游标/事务；
2. **全局单写者**：全进程对同一个库只有一条写连接，所有写被一把锁串行化 ——
   彻底消除"多写并发 → database is locked / 长时间等待 / 写交错"。

## 只在 ``threaded`` 模式生效

``DB_CONN_MODE=static``（默认）时 ``connection_factory.connect`` 走**原逻辑**，本模块不被触及。
``DB_CONN_MODE=threaded`` 时 ``connect()`` 返回 :class:`_RoutedConnection` 代理，由代理透明路由：

- **读语句** → 线程本地读连接（``query_only=ON`` 防御：万一路由判错，写会被 SQLite 拒绝而非静默落到读连接）；
- **写语句** → 全局写连接（进程级锁串行化，``isolation_level=None`` 即 autocommit，写后立即可见于读连接）；
- **显式事务** ``BEGIN`` … ``COMMIT/ROLLBACK`` 内 → 全部走写连接（读到未提交数据也正确）；
- **PRAGMA** → 一律走写连接（PRAGMA 多为写语义，串行化最安全）。

## 为什么用「代理」而不是「改写 267 个调用点」

D03/D04 真正的难点是：全仓有 267 处裸 ``sqlite3.connect`` + 22 个文件走 ``connection_factory``。
逐点改写既慢又易漏，漏一个点就是"一半线程安全、一半不是"。代理在**连接对象**层面拦截，
调用方**零改动**即可获得 threaded 语义；回滚只需 ``DB_CONN_MODE=static`` 重启（D01 的开关）。

## 不变量 / 安全网

- 本模块**绝不改变** ``static`` 模式行为；``static`` 下不 import 本模块的路由分支。
- 写连接用 autocommit，避免 sqlite 隐式事务悬而未决导致读连接看不到刚写的行。
- 线程本地读连接随线程死亡被惰性回收（get 时 prune 死线程），不泄漏。
- 写连接进程退出时 ``atexit`` 关闭。
- 底层 ``sqlite3.connect`` 仍由 D02（``sqlite_pragmas``）全局包裹补 baseline PRAGMA；
  本模块额外对读写连接设 busy_timeout 下限 + ``foreign_keys=ON``，即使 D02 未装载也自给自足。
"""

from __future__ import annotations

import atexit
import logging
import re
import sqlite3
import threading
from collections.abc import Iterable, Iterator, Sequence
from typing import Any

logger = logging.getLogger(__name__)

# ── 写语句识别 ──────────────────────────────────────────────────────────────
# 先看语句开头**第一个关键字**（已 strip / 去注释 / 大写）；BEGIN/COMMIT/ROLLBACK/END
# 走事务控制；PRAGMA 一律走写连接（多为写语义，串行化最安全）。
# 例外：`WITH` 起手且内含 INSERT/UPDATE/DELETE/REPLACE 的 CTE 写语句，首词是 WITH 故
# 单独识别（见下方 _WITH_WRITE_PREFIX）。
_WRITE_RE = re.compile(
    r"^\s*(?:--[^\n]*\n\s*)*"  # 跳过行首注释
    r"(?:INSERT|UPDATE|DELETE|REPLACE|CREATE|DROP|ALTER|ATTACH|DETACH|"
    r"BEGIN|COMMIT|ROLLBACK|END|PRAGMA|REINDEX|VACUUM|TRUNCATE)\b",
    re.IGNORECASE,
)
_TRANSACTION_START = re.compile(r"^\s*(?:--[^\n]*\n\s*)*BEGIN\b", re.IGNORECASE)
_TRANSACTION_END = re.compile(
    r"^\s*(?:--[^\n]*\n\s*)*"
    r"(?:COMMIT|END(?:\s+TRANSACTION)?|ROLLBACK)\b",
    re.IGNORECASE,
)

# WITH 前缀的写语句：CTE 包裹 INSERT/UPDATE/DELETE/REPLACE（WITH + SELECT 仍是读）。
# 误判为"写"比误判为"读"安全（写连接可读，读连接因 query_only 会拒写），故保守地把
# "WITH 起手 + 内含写关键字" 判为写。
_WITH_WRITE_PREFIX = re.compile(r"^\s*(?:--[^\n]*\n\s*)*WITH\b", re.IGNORECASE)
_WRITE_KEYWORD_IN_WITH = re.compile(r"\b(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE | re.DOTALL)

# 写连接 busy_timeout 下限（与 D02 一致）；不足则抬到该值。
_WRITE_BUSY_TIMEOUT = 30000


def _is_write(sql: str) -> bool:
    if _WRITE_RE.match(sql):
        return True
    # WITH 起手且内含写关键字（CTE 包裹的 INSERT/UPDATE/DELETE/REPLACE）→ 走写连接。
    if _WITH_WRITE_PREFIX.match(sql) and _WRITE_KEYWORD_IN_WITH.search(sql):
        return True
    return False


def _is_txn_start(sql: str) -> bool:
    return bool(_TRANSACTION_START.match(sql))


def _is_txn_end(sql: str) -> bool:
    return bool(_TRANSACTION_END.match(sql))


def _apply_read_pragmas(conn: sqlite3.Connection, *, db_path: str) -> None:
    """读连接：设 busy_timeout 下限 + foreign_keys=ON + query_only=ON（防御写）。"""
    try:
        cur = conn.execute("PRAGMA busy_timeout")
        if int(cur.fetchone()[0]) < _WRITE_BUSY_TIMEOUT:
            conn.execute(f"PRAGMA busy_timeout={_WRITE_BUSY_TIMEOUT}")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            conn.execute("PRAGMA query_only=ON")
        except sqlite3.OperationalError:
            # 极老版本无 query_only：退化为普通读连接（仍可被写路由拦截，只是少一层防御）
            logger.debug("[ConnRouter] query_only 不可用（db=%s），跳过防御", db_path)
    except sqlite3.OperationalError as _exc:  # pragma: no cover - PRAGMA 不应失败
        logger.warning("[ConnRouter] 读连接 PRAGMA 设置失败（db=%s）: %s", db_path, _exc)


def _apply_write_pragmas(conn: sqlite3.Connection, *, db_path: str) -> None:
    """写连接：busy_timeout 下限 + foreign_keys=ON + 确保 WAL（多读一写前提）。"""
    try:
        cur = conn.execute("PRAGMA busy_timeout")
        if int(cur.fetchone()[0]) < _WRITE_BUSY_TIMEOUT:
            conn.execute(f"PRAGMA busy_timeout={_WRITE_BUSY_TIMEOUT}")
        conn.execute("PRAGMA foreign_keys=ON")
        # 确保 WAL：若已是 WAL 则幂等；若失败（如其他连接正事务中）忽略。
        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except sqlite3.OperationalError:
            pass
    except sqlite3.OperationalError as _exc:  # pragma: no cover
        logger.warning("[ConnRouter] 写连接 PRAGMA 设置失败（db=%s）: %s", db_path, _exc)


class _RoutedCursor:
    """代理游标：把 execute/executemany 转交回 _RoutedConnection 做读写路由。

    底层游标对象在每次执行时按读写路由**实时创建**，``_last`` 记录「最近一次执行落在
    哪条底层游标」——fetch / 元数据永远从 ``_last`` 读，避免「写后又读」时读错游标。
    """

    def __init__(self, owner: _RoutedConnection) -> None:
        self._owner = owner
        self._last: sqlite3.Cursor | None = None

    def execute(self, sql: str, parameters: Sequence[Any] | None = None) -> _RoutedCursor:
        self._owner._route(sql, parameters, is_script=False, cursor=self)
        return self

    def executemany(self, sql: str, seq_of_parameters: Iterable[Sequence[Any]]) -> _RoutedCursor:
        self._owner._route(sql, seq_of_parameters, is_script=False, many=True, cursor=self)
        return self

    def executescript(self, sql_script: str) -> _RoutedCursor:
        self._owner._route(sql_script, None, is_script=True, cursor=self)
        return self

    # ── fetch / 元数据（永远从最近一次执行的底层游标读）──
    def _active(self) -> sqlite3.Cursor:
        if self._last is None:  # pragma: no cover - 未执行就读，属于误用
            raise sqlite3.ProgrammingError("游标尚未执行任何语句")
        return self._last

    def fetchone(self) -> Any:
        return self._active().fetchone()

    def fetchall(self) -> list[Any]:
        return self._active().fetchall()

    def fetchmany(self, size: int = 0) -> list[Any]:
        return self._active().fetchmany(size)

    def __iter__(self) -> Iterator[Any]:
        return iter(self._active())

    @property
    def description(self) -> Any:
        return self._active().description

    @property
    def rowcount(self) -> int:
        return self._active().rowcount

    @property
    def lastrowid(self) -> int:
        return self._active().lastrowid

    @property
    def connection(self) -> _RoutedConnection:
        return self._owner

    def close(self) -> None:
        if self._last is not None:
            self._last.close()


class _RoutedConnection:
    """sqlite3.Connection 的透明路由代理（仅 threaded 模式使用）。

    不实现 Connection 的**全部**方法，只覆盖 adapter / repository 实际用到的：
    execute / executemany / executescript / cursor / commit / rollback / close /
    interrupt / 上下文管理 / row_factory / isolation_level / in_transaction /
    total_changes / text_factory / __repr__。其余方法按需可补。
    """

    def __init__(self, db_path: str, router: ConnectionRouter) -> None:
        self._db_path = db_path
        self._router = router
        self._in_txn = False
        self._row_factory: Any = None
        self._text_factory: Any = None

    # ── 读写路由核心 ────────────────────────────────────────────────────────
    def _reader(self) -> sqlite3.Connection:
        return self._router._read_conn(self._db_path)

    def _writer(self) -> sqlite3.Connection:
        return self._router._write_conn(self._db_path)

    def _route(
        self,
        sql: str,
        params: Any,
        *,
        is_script: bool,
        many: bool = False,
        cursor: _RoutedCursor | None = None,
    ) -> None:
        sql_str = sql if isinstance(sql, str) else str(sql)
        write = _is_write(sql_str)

        # 显式事务控制：开始 → 后续全走写；结束 → 恢复。
        if _is_txn_start(sql_str):
            self._in_txn = True
        elif _is_txn_end(sql_str):
            self._in_txn = False

        if write or self._in_txn:
            wconn = self._writer()
            with self._router._write_lock(self._db_path):
                c = wconn.cursor()
                if is_script:
                    c.executescript(sql_str)
                elif many:
                    c.executemany(sql_str, params)
                elif params is None:
                    c.execute(sql_str)
                else:
                    c.execute(sql_str, params)
            if cursor is not None:
                cursor._last = c
        else:
            rconn = self._reader()
            c = rconn.cursor()
            if is_script:
                c.executescript(sql_str)
            elif many:
                c.executemany(sql_str, params)
            elif params is None:
                c.execute(sql_str)
            else:
                c.execute(sql_str, params)
            if cursor is not None:
                cursor._last = c

    # ── 直接方法 ────────────────────────────────────────────────────────────
    def execute(self, sql: str, parameters: Sequence[Any] | None = None) -> _RoutedCursor:
        cur = _RoutedCursor(self)
        cur.execute(sql, parameters)
        return cur

    def executemany(self, sql: str, seq_of_parameters: Iterable[Sequence[Any]]) -> _RoutedCursor:
        cur = _RoutedCursor(self)
        cur.executemany(sql, seq_of_parameters)
        return cur

    def executescript(self, sql_script: str) -> _RoutedCursor:
        cur = _RoutedCursor(self)
        cur.executescript(sql_script)
        return cur

    def cursor(self) -> _RoutedCursor:
        return _RoutedCursor(self)

    def commit(self) -> None:
        self._in_txn = False
        with self._router._write_lock(self._db_path):
            self._writer().commit()

    def rollback(self) -> None:
        self._in_txn = False
        with self._router._write_lock(self._db_path):
            self._writer().rollback()

    def close(self) -> None:
        # 代理的底层连接由 router 统一管理（线程本地读连接随线程死亡惰性回收、
        # 全局写连接 atexit 关闭），代理 close **不**关底层 —— 读连接是按 (线程, 库)
        # 共享缓存的，关掉会影响同线程其它代理。调用方按习惯调 close() 即可，无副作用。
        return None

    def interrupt(self) -> None:
        with self._router._write_lock(self._db_path):
            self._writer().interrupt()

    # ── 属性代理 ────────────────────────────────────────────────────────────
    @property
    def row_factory(self) -> Any:
        return self._row_factory

    @row_factory.setter
    def row_factory(self, value: Any) -> None:
        self._row_factory = value
        try:
            self._reader().row_factory = value
        except Exception:  # pragma: no cover
            pass

    @property
    def text_factory(self) -> Any:
        return self._text_factory

    @text_factory.setter
    def text_factory(self, value: Any) -> None:
        self._text_factory = value
        try:
            self._reader().text_factory = value
        except Exception:  # pragma: no cover
            pass

    @property
    def isolation_level(self) -> Any:
        return self._writer().isolation_level

    @isolation_level.setter
    def isolation_level(self, value: Any) -> None:
        with self._router._write_lock(self._db_path):
            self._writer().isolation_level = value

    @property
    def in_transaction(self) -> bool:
        return self._in_txn

    @property
    def total_changes(self) -> int:
        with self._router._write_lock(self._db_path):
            return self._writer().total_changes

    def __enter__(self) -> _RoutedConnection:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if exc_type is not None:
            self.rollback()
        else:
            self.commit()

    def __repr__(self) -> str:
        return f"<RoutedConnection db={self._db_path!r} in_txn={self._in_txn}>"


class ConnectionRouter:
    """per-thread 读连接 + 全局单写者的运行时注册表（进程级单例）。

    通过 :func:`get_router` 获取全局实例。
    """

    def __init__(self) -> None:
        self._read_lock = threading.Lock()
        # {thread_ident: {db_path: sqlite3.Connection}}
        self._reads: dict[int, dict[str, sqlite3.Connection]] = {}
        self._write_lock_registry: dict[str, threading.RLock] = {}
        self._writer_registry: dict[str, sqlite3.Connection] = {}
        self._writer_guard = threading.Lock()
        atexit.register(self._close_all_writers)

    # ── 读连接（线程本地）──
    def _read_conn(self, db_path: str) -> sqlite3.Connection:
        tid = threading.get_ident()
        with self._read_lock:
            self._prune_dead_threads()
            per_thread = self._reads.setdefault(tid, {})
            conn = per_thread.get(db_path)
            if conn is None:
                conn = sqlite3.connect(db_path, check_same_thread=False)
                _apply_read_pragmas(conn, db_path=db_path)
                per_thread[db_path] = conn
            return conn

    def _release_thread_read(self, db_path: str) -> None:
        tid = threading.get_ident()
        with self._read_lock:
            per_thread = self._reads.get(tid)
            if per_thread and db_path in per_thread:
                try:
                    per_thread[db_path].close()
                except Exception:  # pragma: no cover
                    pass
                del per_thread[db_path]

    def _prune_dead_threads(self) -> None:
        alive = threading.enumerate()
        alive_ids = {t.ident for t in alive if t.ident is not None}
        dead = [tid for tid in self._reads if tid not in alive_ids]
        for tid in dead:
            per = self._reads.pop(tid, {})
            for conn in per.values():
                try:
                    conn.close()
                except Exception:  # pragma: no cover
                    pass

    # ── 写连接（全局单写者）──
    def _write_conn(self, db_path: str) -> sqlite3.Connection:
        with self._writer_guard:
            conn = self._writer_registry.get(db_path)
            if conn is None:
                conn = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
                _apply_write_pragmas(conn, db_path=db_path)
                self._writer_registry[db_path] = conn
            return conn

    def _write_lock(self, db_path: str) -> threading.RLock:
        with self._writer_guard:
            lock = self._write_lock_registry.get(db_path)
            if lock is None:
                lock = threading.RLock()
                self._write_lock_registry[db_path] = lock
            return lock

    def _close_all_writers(self) -> None:
        with self._writer_guard:
            for conn in self._writer_registry.values():
                try:
                    conn.close()
                except Exception:  # pragma: no cover
                    pass
            self._writer_registry.clear()

    # ── 对外：返回路由代理 ──────────────────────────────────────────────────
    def routed_connection(self, db_path: str) -> _RoutedConnection:
        return _RoutedConnection(db_path, self)


_ROUTER: ConnectionRouter | None = None
_ROUTER_GUARD = threading.Lock()


def get_router() -> ConnectionRouter:
    """返回进程级单例路由器。"""
    global _ROUTER
    if _ROUTER is None:
        with _ROUTER_GUARD:
            if _ROUTER is None:
                _ROUTER = ConnectionRouter()
    return _ROUTER


def routed_connection(db_path: str) -> _RoutedConnection:
    """``connection_factory.connect`` 在 threaded 模式下调用：返回路由代理。"""
    return get_router().routed_connection(db_path)


__all__ = [
    "ConnectionRouter",
    "get_router",
    "routed_connection",
]
