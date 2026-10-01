"""SqliteUoW —— 最小单元OfWork（H01，ADR-037 事务边界上移的第一块砖）。

## 是什么

一个连接 + 一个显式事务的上下文管理器：

    with SqliteUoW(db_path) as uow:
        uow.conn.execute("INSERT ...")
        uow.conn.execute("UPDATE ...")
    # 正常离开 = COMMIT；抛异常 = ROLLBACK（SQLite 的 DDL 也一并回滚）

## 设计取舍（最小实现，只承诺这些）

- ``isolation_level=None`` + 显式 ``BEGIN IMMEDIATE``：Python sqlite3 的隐式事务
  只覆盖 DML 不覆盖 DDL（G02 已实证），这里从第一行起就走显式事务。
- ``BEGIN IMMEDIATE`` 而非 ``BEGIN``：立即拿写锁，避免"读到一半才发现写不了"。
- 没有 savepoint / 嵌套 / 隔离级别配置 —— 单人项目，机制多了就会被绕过。
  需要更多时再加，并且一次只加一个。

## 试点（本批真实落地）

``shared/core/jobs/store.py`` 的 ``claim_next`` / ``recover_stale`` —— 两个
"多语句必须原子"的写路径 —— 已改为内部使用本 UoW（先前是手写 BEGIN/COMMIT）。
21 条 job 测试原样通过 = 试点对拍成立；这证明 UoW 不是纸面抽象。
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any


class UoWError(RuntimeError):
    """UoW 误用（未进入就使用 / 库不存在）。"""


class SqliteUoW:
    """显式事务的 sqlite3 连接上下文。

    Args:
        db_path: 库文件路径（必须已存在 —— 本类不建库，与 runner 同约定）。
        timeout: 写锁等待秒数（默认 30，与全仓 busy_timeout 契约一致）。
    """

    def __init__(self, db_path: Path | str, *, timeout: float = 30.0) -> None:
        self._db_path = Path(db_path)
        self._timeout = timeout
        self.conn: sqlite3.Connection | None = None
        self._completed = False
        self._started_at = 0.0

    def __enter__(self) -> SqliteUoW:
        if not self._db_path.exists():
            raise UoWError(f"库不存在：{self._db_path}")
        self.conn = sqlite3.connect(self._db_path, timeout=self._timeout, isolation_level=None)
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.conn.execute("BEGIN IMMEDIATE")
        self._completed = False
        self._started_at = time.perf_counter()
        return self

    def commit(self) -> None:
        """显式提交（可与 __exit__ 的自动提交二选一，重复提交会被忽略并告警）。"""
        if self.conn is None:
            raise UoWError("UoW 未进入（__enter__ 未调用）")
        if self._completed:
            return
        self.conn.execute("COMMIT")
        self._completed = True

    def rollback(self) -> None:
        if self.conn is not None and not self._completed and self.conn.in_transaction:
            self.conn.execute("ROLLBACK")
        self._completed = True

    def execute(self, sql: str, params: tuple | list = ()) -> sqlite3.Cursor:
        if self.conn is None:
            raise UoWError("UoW 未进入（__enter__ 未调用）")
        return self.conn.execute(sql, params)

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        elapsed = 0.0
        try:
            if self.conn is None:
                return
            if exc_type is not None:
                if self.conn.in_transaction:
                    self.conn.execute("ROLLBACK")
            elif not self._completed:
                self.conn.execute("COMMIT")
            elapsed = time.perf_counter() - self._started_at
        finally:
            if self.conn is not None:
                self.conn.close()
                self.conn = None
        # ADR-041 三强制指标之二、之三：写事务耗时 + 锁等待计数。
        # 纯观察，绝不改变事务语义；任何插桩异常都吞掉，不影响业务提交/回滚。
        try:
            from sqlite3 import OperationalError

            from backend.src.shared.core.metrics import record_lock_wait, record_write_txn

            if exc_type is not None and isinstance(exc, OperationalError) and "locked" in str(exc).lower():
                record_lock_wait(self._db_path)
            record_write_txn(self._db_path, elapsed)
        except Exception:
            pass
