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


def connect(db_path: str | Path, *, timeout: float = 30.0) -> sqlite3.Connection:
    """创建 SQLite 连接并设置并发安全参数。

    Args:
        db_path: 数据库文件路径
        timeout: sqlite3.connect 的 timeout 参数（秒），默认 30

    Returns:
        已配置并发安全 PRAGMA 的 sqlite3.Connection
    """
    conn = sqlite3.connect(str(db_path), timeout=timeout)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn
