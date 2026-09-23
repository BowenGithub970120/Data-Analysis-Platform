"""
数据库注册初始化 — 统一管理所有 SQLite 连接
============================================

在应用启动时调用 register_all_databases() 注册所有已知数据库到 DatabaseRegistry。
之后通过 registry 获取连接，消除散落的 sqlite3.connect 和 create_engine。

用法：
    from backend.src.db.db_init import register_all_databases, get_db_connection

    # 应用启动时
    register_all_databases()

    # 获取原始 sqlite3 连接（兼容旧代码）
    conn = get_db_connection("unified")

    # 获取 SQLAlchemy 会话
    with registry.get_session("unified") as session:
        ...
"""

import logging
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from backend.src.db.registry import registry
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

# ━━━ 所有已知数据库定义 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# (注册名, settings 属性名或路径, 是否为主数据库)
_KNOWN_DATABASES: list[tuple[str, str, bool]] = [
    ("unified", "DB_DIR", True),  # 主数据库 — unified.db
    ("logs", "DB_PATH_LOGS", False),
    ("article", "DB_PATH_ARTICLE", False),
    ("dict", "DB_PATH_DICT", False),
    ("profit", "DB_PATH_PROFIT", False),
    ("beeftochina", "DB_PATH_BEEFTOCHINA", False),
    ("mooket", "DB_PATH_MOOKET", False),
    ("roujiaosuo", "DB_PATH_ROUJIAOSUO", False),
    ("beef_cattle", "DB_PATH_BEEF_CATTLE", False),
    ("customer", "DB_PATH_CUSTOMER", False),
    ("market_insight", "DB_PATH_MARKET_INSIGHT", False),
    ("break_even", "DB_PATH_BREAK_EVEN", False),
    ("base_data", "DB_PATH_BASE_DATA", False),
    # ━━━ Cattle Global DDD — 14 个数据源 + 统一主库 ━━━━
    ("cattle_global", "DB_PATH_CATTLE_GLOBAL", False),
    ("argentina", "DB_PATH_ARGENTINA", False),
    ("brazil", "DB_PATH_BRAZIL", False),
    ("usa", "DB_PATH_USA", False),
    ("australia", "DB_PATH_AUSTRALIA", False),
    ("canada", "DB_PATH_CANADA", False),
    ("europe", "DB_PATH_EUROPE", False),
    ("new_zealand", "DB_PATH_NEW_ZEALAND", False),
    ("uruguay", "DB_PATH_URUGUAY", False),
    ("climate", "DB_PATH_CLIMATE", False),
    ("comtrade", "DB_PATH_COMTRADE", False),
    ("fao", "DB_PATH_FAO", False),
    ("mla", "DB_PATH_MLA", False),
    ("owid", "DB_PATH_OWID", False),
    # ━━━ 海运运价模块 ━━━━
    ("shipping_freight", "DB_PATH_SHIPPING_FREIGHT", False),
]


def register_all_databases() -> None:
    """注册所有已知数据库到全局 DatabaseRegistry。

    在应用 lifespan 启动时调用一次。
    """
    registered = 0
    for name, attr_name, is_primary in _KNOWN_DATABASES:
        try:
            # 注意：settings.DB_DIR 是"目录"属性——unified 主库必须显式拼 unified.db。
            # 旧写法 getattr(settings, "DB_DIR") 拿到目录后当作库文件注册，导致
            # sqlite 探活报 "unable to open database file"、/readyz 恒 degraded。
            if attr_name == "DB_DIR":
                db_path = settings.DB_DIR / "unified.db"
            else:
                db_path = getattr(settings, attr_name, None)
                if db_path is None:
                    logger.debug("[DBInit] 跳过未配置的数据库: %s", name)
                    continue

            if isinstance(db_path, str):
                db_path = Path(db_path)

            registry.register(name, db_path, is_primary=is_primary)
            registered += 1
        except Exception as e:
            logger.warning("[DBInit] 注册数据库失败: %s → %s", name, e)

    logger.info("[DBInit] 已注册 %d 个数据库到 DatabaseRegistry", registered)


def get_db_connection(name: str, timeout: int = 30) -> sqlite3.Connection:
    """获取原始 sqlite3 连接（兼容旧代码）。

    逐步替换散落的 sqlite3.connect(path) 调用。

    Args:
        name: 数据库注册名（如 "unified", "logs"）
        timeout: 连接超时（秒）

    Returns:
        sqlite3.Connection 实例

    Raises:
        KeyError: 数据库未注册
    """
    db_path = registry.get_path(name)
    conn = sqlite3.connect(str(db_path), timeout=timeout)
    # 应用 SQLite 优化
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA cache_size=-64000")
    return conn


@contextmanager
def get_db_cursor(name: str, timeout: int = 30) -> Generator[sqlite3.Cursor, None, None]:
    """获取 sqlite3 游标（上下文管理器，自动提交/关闭）。

    用法：
        with get_db_cursor("logs") as cur:
            cur.execute("INSERT INTO ...")
            # 退出时自动 commit + close

    替代旧代码中的：
        conn = sqlite3.connect(path)
        try:
            cursor = conn.cursor()
            cursor.execute(...)
            conn.commit()
        finally:
            conn.close()
    """
    conn = get_db_connection(name, timeout)
    try:
        cursor = conn.cursor()
        yield cursor
        conn.commit()
    except Exception as _exc:
        logger.exception("Suppressed error in db_init")
        conn.rollback()
        raise
    finally:
        conn.close()


# ━━━ 便捷别名 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_unified_connection(timeout: int = 30) -> sqlite3.Connection:
    """快捷获取 unified.db 的 sqlite3 连接。"""
    return get_db_connection("unified", timeout)


def get_logs_connection(timeout: int = 30) -> sqlite3.Connection:
    """快捷获取 logs.db 的 sqlite3 连接。"""
    return get_db_connection("logs", timeout)
