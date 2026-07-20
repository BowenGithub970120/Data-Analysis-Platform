"""Shipping 模块测试 fixtures。

提供临时 SQLite 内存数据库、mock HTTP 响应等共享设施。
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Generator

import pytest
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend.db.base import Base

# 抑制 SQLAlchemy 日志噪音
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SQLite 内存数据库
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture(scope="function")
def memory_db() -> Generator[sqlite3.Connection, None, None]:
    """创建临时 SQLite 内存数据库，含 shipping 表结构。

    每次测试获得独立的内存数据库实例，测试结束后自动关闭。

    Yields:
        已初始化表结构的 sqlite3 连接对象。
    """
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    # 创建 shipping_routes 表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS shipping_routes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            route_code TEXT NOT NULL UNIQUE,
            route_name TEXT,
            route_type TEXT,
            source_name TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # 创建 shipping_prices 表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS shipping_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            route_id INTEGER NOT NULL,
            price_date TEXT NOT NULL,
            index_value REAL,
            prev_value REAL,
            change_pct REAL,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(route_id, price_date),
            FOREIGN KEY (route_id) REFERENCES shipping_routes(id)
        )
    """)

    # 预置测试用航线数据
    _seed_routes(conn)

    yield conn
    conn.close()


def _seed_routes(conn: sqlite3.Connection) -> None:
    """预置测试用航线记录。

    覆盖 CICFI/SCFI/CCFI/BDI/BDTI 所需的航线。
    """
    routes: list[tuple[str, str, str]] = [
        # CICFI 航线 (4 条)
        ("CICFI_SAM", "南美→中国", "import"),
        ("CICFI_AUS", "澳新→中国", "import"),
        ("CICFI_USW", "美西→中国", "import"),
        ("CICFI_USE", "美东→中国", "import"),
        # SCFI 航线 (16 条)
        ("SCFI_COMP", "综合指数", "export"),
        ("SCFI_EUR", "欧洲基本港", "export"),
        ("SCFI_MED", "地中海基本港", "export"),
        ("SCFI_USW", "美西基本港", "export"),
        ("SCFI_USE", "美东基本港", "export"),
        ("SCFI_PG", "波斯湾基本港", "export"),
        ("SCFI_ANZ", "澳新基本港", "export"),
        ("SCFI_SAF", "南非基本港", "export"),
        ("SCFI_SAM", "南美基本港", "export"),
        ("SCFI_WAF", "西非基本港", "export"),
        ("SCFI_JPN_KOR", "日本关西", "export"),
        ("SCFI_SEA", "东南亚基本港", "export"),
        ("SCFI_KOR", "韩国基本港", "export"),
        ("SCFI_TAIWAN", "台湾基本港", "export"),
        ("SCFI_HKG", "香港基本港", "export"),
        ("SCFI_EAST_AFR", "东非基本港", "export"),
        # CCFI 航线 (13 条)
        ("CCFI_COMP", "运价综合指数", "export"),
        ("CCFI_EUR", "欧洲航线", "export"),
        ("CCFI_MED", "地中海航线", "export"),
        ("CCFI_USW", "美西航线", "export"),
        ("CCFI_USE", "美东航线", "export"),
        ("CCFI_PG", "波斯湾/红海航线", "export"),
        ("CCFI_ANZ", "澳新航线", "export"),
        ("CCFI_SAF", "南非航线", "export"),
        ("CCFI_SAM", "南美航线", "export"),
        ("CCFI_WA_EA", "东西非航线", "export"),
        ("CCFI_JPN", "日本航线", "export"),
        ("CCFI_SEA", "东南亚航线", "export"),
        ("CCFI_KOR", "韩国航线", "export"),
        # BDI 航线 (5 条)
        ("BDI_IDX", "波罗的海干散货运价指数", "dry_bulk"),
        ("BCI_IDX", "波罗的海海岬型船运价指数", "dry_bulk"),
        ("BPI_IDX", "波罗的海巴拿马型船运价指数", "dry_bulk"),
        ("BSI_IDX", "波罗的海超灵便型船运价指数", "dry_bulk"),
        ("BHSI_IDX", "波罗的海灵便型船运价指数", "dry_bulk"),
        # BDTI 航线 (2 条)
        ("BDTI_IDX", "波罗的海原油油轮运价指数", "tanker"),
        ("BCTI_IDX", "波罗的海成品油油轮运价指数", "tanker"),
    ]

    conn.executemany(
        "INSERT OR IGNORE INTO shipping_routes (route_code, route_name, route_type) VALUES (?, ?, ?)",
        routes,
    )
    conn.commit()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Mock DB path
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture(scope="function")
def db_path(memory_db: sqlite3.Connection, tmp_path) -> str:
    """将内存数据库写入临时文件，返回路径供 adapter 使用。

    Adapter 的 fetch_xxx(db_path) 接口要求文件路径，
    而内存数据库不支持文件路径。此 fixture 将内存 DB
    复制到临时文件供 adapter 使用。
    """
    import shutil

    db_file = tmp_path / "shipping_freight.db"

    # 先导出内存 DB 到临时文件
    disk_conn = sqlite3.connect(str(db_file))
    memory_db.backup(disk_conn)
    disk_conn.close()

    return str(db_file)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SQLAlchemy session（Collector 测试需要）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture(scope="function")
def engine() -> Generator[Engine, None, None]:
    """创建 in-memory SQLite 引擎，测试结束后销毁。"""
    eng = create_engine("sqlite:///:memory:", echo=False)

    @event.listens_for(eng, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    yield eng
    eng.dispose()


@pytest.fixture(scope="function")
def session(engine: Engine) -> Generator[Session, None, None]:
    """创建绑定 in-memory 引擎的测试会话。

    自动创建所有已注册的 ORM 表，测试结束后回滚。
    """
    Base.metadata.create_all(bind=engine)

    SessionLocal = sessionmaker(bind=engine)
    sess = SessionLocal()

    yield sess

    sess.rollback()
    sess.close()
    Base.metadata.drop_all(bind=engine)
