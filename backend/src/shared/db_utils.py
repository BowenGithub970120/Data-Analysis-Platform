"""统一 sqlite3 连接上下文（C1 修复）。

## 为什么需要这个模块

全仓存在大量裸 ``sqlite3.connect()`` 调用，且**无一设置** ``journal_mode=WAL`` 与
``busy_timeout``。高并发（多进程/多线程读写）下极易触发 ``database is locked``。

``backend/src/shared/core/sqlite_pragmas.py`` 已在进程启动时对**全局** ``sqlite3.connect``
做了包装（补 baseline PRAGMA），但：

1. 该包装仅在 ``bootstrap/lifespan.py`` 启动时生效，部分**直接以脚本/子进程方式**
   运行的路径（Scrapy 子进程、CLI 脚本）不会经过 lifespan，PRAGMA 不生效。
2. 裸 ``sqlite3.connect()`` 默认 ``timeout=5``（秒），并发写仍可能瞬间锁死。

本模块提供**显式、可靠**的统一入口：``get_db_connection`` 上下文管理器，
每次连接都显式设置 ``journal_mode=WAL`` + ``busy_timeout=5000`` + 自动 commit/rollback/close。

## 用法

    from backend.src.shared.db_utils import get_db_connection

    with get_db_connection(db_path) as conn:
        conn.execute("INSERT ...", params)

## 边界

- **不改业务逻辑**：只发 3 条 PRAGMA + 事务生命周期管理。
- 与全局 ``sqlite_pragmas.install()`` **叠加**而非替代：即便全局包装未装，
  本上下文管理器也能独立保证 PRAGMA 生效。
- 读取路径（只读查询）也走 WAL，避免与写进程互斥。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def get_db_connection(db_path: str, timeout: int = 30) -> Iterator[sqlite3.Connection]:
    """统一 sqlite3 连接上下文，自动设置 WAL + busy_timeout。

    Args:
        db_path: SQLite 数据库文件路径。
        timeout: 连接超时（秒），默认 30s。作为 ``sqlite3.connect(timeout=...)`` 传入，
            与 ``busy_timeout=5000`` 双保险（前者是 connect 层等待，后者是语句层等待）。

    Yields:
        已设置好 PRAGMA 的 ``sqlite3.Connection``（row_factory 未设，调用方按需 ``conn.row_factory = sqlite3.Row``）。

    - 干净退出时自动 ``commit()``；
    - 异常时自动 ``rollback()`` 并重新抛出；
    - 无论成功失败都 ``close()``。
    """
    conn = sqlite3.connect(db_path, timeout=timeout)
    # 显式 WAL + busy_timeout，确保即使全局 sqlite_pragmas 未启用也生效。
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


__all__ = ["get_db_connection"]
