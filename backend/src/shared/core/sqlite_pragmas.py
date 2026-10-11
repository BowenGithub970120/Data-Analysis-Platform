"""统一 SQLite baseline PRAGMA 注入（D02 / ADR-035）。

## 为什么需要这个模块

``backend/src/db/engine.py`` 的 SQLAlchemy 引擎路径，已经在 ``connect`` 事件里给连接设了
``journal_mode=WAL / busy_timeout=30000 / foreign_keys=ON / cache_size=-64000``。
但全仓仍有 **大量裸 ``sqlite3.connect()``**（见 ADR-035 / 架构体检），它们**没有任何
PRAGMA**：``busy_timeout`` 默认 0（遇锁即抛）、``foreign_keys`` 默认 OFF、``cache_size`` 默认 -2000。
这正是"随机 ``database is locked`` / 长等待"的根因之一。

C02b（``sqlite_instrumentation.py``）只做**观测**（捕获锁等待并计数），明确**不改 PRAGMA**
（见其模块 docstring 边界）。统一 PRAGMA 是 D02 的独立职责 —— 把引擎路径已有的 baseline
**延伸到全仓所有**连接。

## 做法：一个全局包装，包裹（非替换）C02b

把 ``sqlite3.connect`` 换成"先调用**当前** connect（可能是 C02b 插桩版，也可能是原生版）
→ 再补 baseline PRAGMA"的版本。

- 若 C02b 已装：本模块包裹在它外层，两条能力**叠加**（锁等待计数 + baseline PRAGMA 同时生效）。
- 若 C02b 未装：本模块直接包裹原生 connect。

⚠️ **安装顺序**：``sqlite_pragmas.install()`` 必须在 ``sqlite_instrumentation.install()``
**之后**调用（见 ``bootstrap/lifespan.py``）。否则若 C02b 后装会覆写 ``sqlite3.connect``、
把本模块挤出链路。本模块在 install 时捕获"当时的 connect"作下层，所以装在 C02b 之后即正确包裹它。

## baseline 内容（与 engine.py 对齐，且**不碰 synchronous**）

- ``busy_timeout=30000``：以 baseline 为**下限**补足。当前 SQLite 原生默认在本环境是 5000
  （非 0），且部分调用方可能显式设过更小/更大的值。语义：若连接当前 ``busy_timeout``
  **< baseline**，抬到 baseline（保证任何连接至少等 30s，消除"遇锁即抛"）；若调用方已设
  **≥ baseline**（如刻意更大的值），尊重之，不覆盖。
- ``foreign_keys=ON``（覆盖默认 OFF）。
- ``cache_size=-64000``（64MB 页缓存，覆盖默认 -2000）。
- ``journal_mode``：**保留各库现有值**；只对 ``scheduler.db``（J05 原子认领库）确保 ``WAL``。
  不强行给所有库开 WAL —— 那是行为变更，需单独验证（见下"逃生口"）。

## 边界（明确不做的事）

- **不碰 ``synchronous``**：全仓 44 处刻意 ``PRAGMA synchronous=OFF``（性能权衡），本模块不改。
- **不做任何事务语义改动**：只发 4 条 PRAGMA，且每条独立 ``try/except``，单条失败不影响其他。
- 每条 PRAGMA 失败只记 WARNING，**绝不抛** —— 连接必须能建出来（调优失败不得阻断业务）。

## 逃生口

- ``SQLITE_PRAGMA=0``（或 ``false`` / ``no``）：完全不装本模块，回到"仅 C02b 观测 / 全仓无
  baseline PRAGMA"的现状。出问题 ``重启 + 设该 env`` 即分钟级回滚（与 ``DB_CONN_MODE`` 同哲学）。
- 与 ``SQLITE_INSTRUMENTATION=0`` 正交：两者是独立开关。
"""

from __future__ import annotations

import logging
import os
import sqlite3

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

#: 进程级原生 connect，模块导入时捕获一次。uninstall / 测试复位的最终兜底。
_ORIGINAL_CONNECT = sqlite3.connect

#: 安装时捕获的"下层 connect"（可能是 C02b 插桩版或原生版）。
_WRAPPED_CONNECT = None

INSTALLED = False

# ── baseline PRAGMA 常量 ────────────────────────────────────────────────────
_BASELINE_BUSY_TIMEOUT = 30000
_BASELINE_CACHE_SIZE = -64000

#: 需要强制 WAL 的库（J05 原子认领库：多进程并发认领，WAL 是并发语义前提）。
#: 仅按文件名精确匹配，避免误伤其它库。
_SCHEDULER_DB_NAMES = ("scheduler.db",)


def _is_scheduler_db(db_arg: object) -> bool:
    try:
        name = os.path.basename(str(db_arg))
    except Exception:  # pragma: no cover - 异常路径，basename 几乎不会失败
        return False
    return name in _SCHEDULER_DB_NAMES


def _apply_baseline_pragma(conn: sqlite3.Connection, db_arg: object) -> None:
    """对单条连接补 baseline PRAGMA。每条独立 try/except，互不牵连。"""
    # busy_timeout：以 baseline 为**下限**补足。
    # 当前 SQLite 原生默认在本环境是 5000（非 0），且部分调用方可能显式设过更小/更大的值。
    # 语义：若当前值 < baseline，抬到 baseline（保证任何连接至少等 30s，消除锁即抛）；
    # 若调用方已设 ≥ baseline（如刻意更大），尊重之，不覆盖。
    try:
        current = conn.execute("PRAGMA busy_timeout").fetchone()[0]
        if int(current) < _BASELINE_BUSY_TIMEOUT:
            conn.execute(f"PRAGMA busy_timeout={_BASELINE_BUSY_TIMEOUT}")
    except Exception:  # pragma: no cover - PRAGMA 不应失败，但失败不得影响建连
        logger.warning("[SQLite] baseline busy_timeout 设置失败（db=%s）", db_arg)

    # foreign_keys=ON（覆盖默认 OFF）。
    try:
        conn.execute("PRAGMA foreign_keys=ON")
    except Exception:  # pragma: no cover
        logger.warning("[SQLite] baseline foreign_keys 设置失败（db=%s）", db_arg)

    # cache_size=-64000（64MB 页缓存，覆盖默认 -2000）。
    try:
        conn.execute(f"PRAGMA cache_size={_BASELINE_CACHE_SIZE}")
    except Exception:  # pragma: no cover
        logger.warning("[SQLite] baseline cache_size 设置失败（db=%s）", db_arg)

    # journal_mode：保留各库现有值；仅 scheduler.db 确保 WAL。
    if _is_scheduler_db(db_arg):
        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except Exception:  # pragma: no cover
            logger.warning("[SQLite] scheduler.db 强制 WAL 失败（db=%s）", db_arg)


def _pragmatized_connect(*args, **kwargs):
    """替换 ``sqlite3.connect`` 的包装器：包裹下层 connect，再补 baseline PRAGMA。

    尊重调用方显式传入的 ``factory``：下层 connect（C02b）若已设置 factory，
    这里不再碰它 —— 我们只在拿到连接后补 PRAGMA。
    """
    conn = _WRAPPED_CONNECT(*args, **kwargs)
    db_arg = args[0] if args else kwargs.get("database", "unknown")
    _apply_baseline_pragma(conn, db_arg)
    return conn


def install() -> bool:
    """安装全局 baseline PRAGMA 注入。幂等；返回是否已启用。

    ⚠️ 必须在 ``sqlite_instrumentation.install()`` 之后调用（见模块 docstring）。
    """
    global INSTALLED, _WRAPPED_CONNECT
    if INSTALLED:
        return True
    if not settings.SQLITE_PRAGMA_ENABLED:
        logger.info("[SQLite] 统一 baseline PRAGMA 已按 SQLITE_PRAGMA_ENABLED=False 关闭")
        return False

    # 捕获"当前"的 sqlite3.connect（可能是 C02b 插桩版，也可能仍是原生版），包裹它。
    _WRAPPED_CONNECT = sqlite3.connect
    sqlite3.connect = _pragmatized_connect  # type: ignore[assignment]
    INSTALLED = True
    logger.info(
        "[SQLite] 统一 baseline PRAGMA 已启用：所有 sqlite3.connect 连接将补 "
        "busy_timeout=%d(未设时) / foreign_keys=ON / cache_size=%d；scheduler.db 强制 WAL；"
        "不动 synchronous、保留其它库 journal_mode。",
        _BASELINE_BUSY_TIMEOUT,
        _BASELINE_CACHE_SIZE,
    )
    return True


def uninstall() -> None:
    """卸载（主要供测试）。还原到安装前的 connect。"""
    global INSTALLED, _WRAPPED_CONNECT
    if INSTALLED and _WRAPPED_CONNECT is not None:
        sqlite3.connect = _WRAPPED_CONNECT  # type: ignore[assignment]
        INSTALLED = False
        _WRAPPED_CONNECT = None


__all__ = [
    "INSTALLED",
    "_BASELINE_BUSY_TIMEOUT",
    "_BASELINE_CACHE_SIZE",
    "_SCHEDULER_DB_NAMES",
    "install",
    "uninstall",
]
