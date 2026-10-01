"""SQLite 全局插桩 —— 让"锁等待"在**全仓**可见（C02b / ADR-041）。

## 为什么要走到全局 monkeypatch 这一步

`connection_factory.connect()` 只覆盖 22/148 个文件的连接；剩下的 304 处裸
`sqlite3.connect()`（148 个文件）没有任何指标。而架构体检的头号风险恰恰是：

    StaticPool 全进程一条连接 + 未设 busy_timeout
    → 5s 后抛 "database is locked"
    → 表现为随机 500
    → **没有锁等待指标，所以无法归因**
    → 只能重启

只给 15% 的连接埋点比不埋更危险：读数会系统性偏低，而你会信它
（"锁等待只有 5 次/天"，实际是 15% 采样的 5 次）。

逐文件改 304 处不现实（而且 AGENTS 已定"渐进收口 + 门禁卡增量"的路径）。
所以这里改用**一个全局包装**：把 `sqlite3.connect` 换成注入 `factory=` 的版本，
让返回的连接在 `execute / executemany / commit` 里捕获
`OperationalError: database is locked` 并计数。这样**所有**连接都被覆盖，
不需要改任何调用点。

## 边界（明确不做的事）

- **不改任何 PRAGMA**。统一 PRAGMA 是 ADR-035 / 任务 D02 的内容，现已落地在
  ``shared/core/sqlite_pragmas.py``，并在 ``bootstrap/lifespan.py`` 中**装在 C02b 之后**
  包裹本模块（见该模块 docstring 的安装顺序约定）。本模块仍只做**观测**，不改行为；
  D02 模块负责"让锁能被看见"之外的 baseline PRAGMA 注入。两者叠加、互不替换。
- **默认不装 trace 回调**（逐语句回调有可观开销，且单连接共享场景下会混入
  Python 执行间隙导致计数偏高）。慢 SQL 计数（`sql_slow_query_total`）默认仍
  **不**生效（`install_slow_query_trace` 是纯观测、零副作用的死代码被激活）。
  需显式 `SQL_SLOW_QUERY_TRACE=1` 才对**所有**连接（含读路径）开启逐语句慢 SQL
  计时；排障/定位慢查询时按需打开，平时保持关闭。
- 可用 `SQLITE_INSTRUMENTATION=0` 关闭本模块全部插桩（排障时的逃生口）。
"""

from __future__ import annotations

import logging
import os
import sqlite3

logger = logging.getLogger(__name__)

_installed = False
_original_connect = sqlite3.connect


def _record_lock(db_path: object) -> None:
    from backend.src.shared.core.metrics import record_lock_wait

    try:
        record_lock_wait(db_path)
    except Exception:  # pragma: no cover - 指标不可用不得影响业务
        logger.debug("[SQLite] 锁等待计数失败", exc_info=False)


class InstrumentedConnection(sqlite3.Connection):
    """:class:`sqlite3.Connection` 的子类：捕获锁等待并计数。

    只包一层 try/except 后**原样重新抛出** —— 对调用方完全透明，
    不吞异常、不改返回、不改事务语义。
    """

    #: 由 connect 包装器在实例化后写入，用于指标 label
    _instrument_db_label = "unknown"

    def _label(self) -> str:
        return getattr(self, "_instrument_db_label", "unknown")

    def execute(self, *args, **kwargs):  # type: ignore[override]
        try:
            return super().execute(*args, **kwargs)
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc).lower():
                _record_lock(self._label())
            raise

    def executemany(self, *args, **kwargs):  # type: ignore[override]
        try:
            return super().executemany(*args, **kwargs)
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc).lower():
                _record_lock(self._label())
            raise

    def commit(self):  # type: ignore[override]
        try:
            return super().commit()
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc).lower():
                _record_lock(self._label())
            raise


def _instrumented_connect(*args, **kwargs):
    """替换 ``sqlite3.connect`` 的包装器。

    尊重调用方显式传入的 ``factory``：如果调用方自己指定了连接工厂，
    我们**不覆盖**它（避免破坏对方的定制），只是不再插桩那条连接。
    """
    if "factory" not in kwargs:
        kwargs["factory"] = InstrumentedConnection
    conn = _original_connect(*args, **kwargs)
    try:
        db_arg = args[0] if args else kwargs.get("database", "unknown")
        conn._instrument_db_label = _db_label(db_arg)  # noqa: SLF001
    except Exception:  # pragma: no cover
        pass

    # C13：慢 SQL 逐语句计时（默认关闭——逐语句 trace 回调有可观开销，且单连接
    # 共享场景下会混入 Python 执行间隙，计数偏高）。仅当显式 SQL_SLOW_QUERY_TRACE=1
    # 时开启：开启后**所有**连接（含读路径）的慢语句都计入 sql_slow_query_total。
    # 这把 metrics.py 里已写好但一直未接线的 install_slow_query_trace 真正用起来，
    # 让"读路径慢查询画像"从不可观测变为可归因。任何插桩异常都吞掉，不影响业务连接。
    if os.environ.get("SQL_SLOW_QUERY_TRACE", "").strip() == "1":
        try:
            from backend.src.shared.core.metrics import install_slow_query_trace

            install_slow_query_trace(conn, conn._instrument_db_label)
        except Exception:  # pragma: no cover - 插桩失败不得影响业务
            logger.debug("[SQLite] 慢 SQL 插桩失败（已跳过）", exc_info=False)

    return conn


def _db_label(db_arg: object) -> str:
    from pathlib import Path

    try:
        return Path(str(db_arg)).name or "memory"
    except Exception:  # pragma: no cover
        return "unknown"


def install() -> bool:
    """安装全局插桩。幂等；返回是否已启用。"""
    global _installed
    if _installed:
        return True
    if os.environ.get("SQLITE_INSTRUMENTATION", "").strip().lower() in ("0", "false", "no"):
        logger.info("[SQLite] 全局锁等待插桩已按 SQLITE_INSTRUMENTATION=0 关闭")
        return False

    sqlite3.connect = _instrumented_connect  # type: ignore[assignment]
    _installed = True

    # 自曝覆盖率：锁等待计数现在覆盖**全部**连接（1.0）；
    # 慢 SQL 计数仍只在 connection_factory 路径（0.15），两者必须分开标。
    try:
        from backend.src.shared.core.metrics import mark_sql_coverage

        mark_sql_coverage("sqlite3.connect (lock waits)", 1.0)
    except Exception:  # pragma: no cover
        pass

    logger.info(
        "[SQLite] 全局插桩已启用：所有 sqlite3.connect 连接的锁等待将计入 "
        "sqlite_lock_wait_total（慢 SQL 计数仍只覆盖 connection_factory 路径）"
    )
    return True


def uninstall() -> None:
    """卸载（主要供测试使用）。"""
    global _installed
    if _installed:
        sqlite3.connect = _original_connect  # type: ignore[assignment]
        _installed = False
