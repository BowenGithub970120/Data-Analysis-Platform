"""统一的 SQLite 连接工厂。

为所有 adapter / repository 提供一致的并发安全连接：
- PRAGMA busy_timeout=30000：避免 SQLITE_BUSY 错误（默认 0 遇锁即抛）
- PRAGMA journal_mode=WAL：允许多读一写并发
- PRAGMA synchronous=NORMAL：WAL 模式下平衡性能与安全性

使用方式:
    from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

    conn = connect(db_path)
    # 直接使用，无需再手动设置 PRAGMA

迁移说明:
    所有使用裸 sqlite3.connect() 的 adapter 应逐步迁移到此工厂函数。
    已迁移的 adapter:
      - shipping: wci_adapter, bdi_adapter, bdti_adapter, scfi_adapter, ccifi_adapter, cicfi_adapter
      - cattle_global: argentina_ipcva, argentina_magyp, australia_abs, australia_mla,
        brazil_cepea, brazil_secex, climate_adapter, grain_futures_adapter,
        ers_adapter, mars_adapter
    其他 adapter 请参考这些示范文件。
"""

import sqlite3
from pathlib import Path

from backend.src.shared.core.db_conn_mode import THREADED, get_conn_mode
from backend.src.shared.core.metrics import install_slow_query_trace, mark_sql_coverage


def connect(db_path: str | Path, *, timeout: float = 30.0) -> sqlite3.Connection:
    """创建 SQLite 连接并设置并发安全参数。

    Args:
        db_path: 数据库文件路径
        timeout: sqlite3.connect 的 timeout 参数（秒），默认 30

    Returns:
        已配置并发安全 PRAGMA 的 sqlite3.Connection

    连接模型（ADR-035 / D01-D04）：
    - ``DB_CONN_MODE=static``（默认）：返回原生连接（**行为不变**，本函数历史语义）。
    - ``DB_CONN_MODE=threaded``：返回 :class:`_RoutedConnection` 代理（per-thread 读 +
      全局单写者，D03/D04）。代理透明路由读写，**调用方零改动**。回滚 = 切回 static 重启。
    """
    # 覆盖率记账只看"走了本工厂"这一事实，与模式无关。
    _mark_instrumented(db_path)

    if get_conn_mode() == THREADED:
        from backend.src.shared.core.connection_router import routed_connection

        return routed_connection(str(db_path))

    conn = sqlite3.connect(str(db_path), timeout=timeout)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA synchronous=NORMAL")

    # ADR-041 慢 SQL 插桩：仅覆盖走本工厂的连接。
    # ⚠️ 全仓仍有大量裸 sqlite3.connect()，因此 sql_metrics_coverage_ratio
    #    会自曝真实覆盖率 —— 不要凭本指标读数断言"全系统没有慢查询"。
    install_slow_query_trace(conn, db_path)
    return conn


# 本工厂当前承担全仓连接的比例（估计值，改插桩范围时同步更新）。
# 依据：体检报告 connection_factory 被 22 个文件使用，全仓 148 个文件有裸 connect。
_COVERAGE_RATIO = 0.15
_coverage_marked = False


def _mark_instrumented(db_path: str | Path) -> None:
    global _coverage_marked
    if _coverage_marked:
        return
    mark_sql_coverage("connection_factory", _COVERAGE_RATIO)
    _coverage_marked = True
