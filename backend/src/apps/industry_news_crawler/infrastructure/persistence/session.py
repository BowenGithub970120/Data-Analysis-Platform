"""
industry_news_crawler 数据库会话模块
===========================

ADR-001: 替换裸 sqlite3.connect() 为 SQLAlchemy Session。

用法：
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.session import get_session

    with get_session() as session:
        rows = session.execute(text("SELECT * FROM articles")).fetchall()

迁移说明：
    - get_conn() → get_session()，返回 SQLAlchemy Session 而非 sqlite3.Connection
    - session.execute(text(sql), params) 替代 conn.execute(sql, params)
    - row["col"] 访问方式不变（SQLAlchemy Row 兼容 dict 访问）
    - session.commit() 由上下文管理器自动处理
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from backend.src.apps.industry_news_crawler.infrastructure import config  # 模块本身（DB_PATH 等常量定义在其上）
from backend.src.apps.industry_news_crawler.infrastructure.persistence.orm import Base

logger = logging.getLogger(__name__)

_engine = None
_SessionLocal = None


def _get_engine():
    """获取或创建引擎（单例）"""
    global _engine, _SessionLocal

    if _engine is not None:
        return _engine

    db_url = f"sqlite:///{config.DB_PATH}"
    logger.info(f"[industry_news_crawler] 数据库引擎初始化: {db_url}")

    _engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
        pool_pre_ping=True,
        echo=False,
    )

    # SQLite WAL 模式 + 性能优化
    if "sqlite" in db_url:

        @event.listens_for(_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA cache_size=-16000")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA temp_store=MEMORY")
            cursor.execute("PRAGMA mmap_size=67108864")
            cursor.close()

    _SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False)
    return _engine


@contextmanager
def get_session() -> Iterator[Session]:
    """获取数据库会话（替代 get_conn()）。

    Yields:
        SQLAlchemy Session 实例
    """
    if _SessionLocal is None:
        _get_engine()

    session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as _exc:
        # 2026-12-30：表尚未由迁移建出时（隔离环境 / 首次部署，实测
        # `no such table: monitor_progress`）属可预期降级，降为 WARNING，
        # 避免「装配正常」被误读成故障；异常类型仍完整记录便于定位。
        logger.warning("Session error [%s]: %s", type(_exc).__name__, _exc)
        session.rollback()
        raise
    finally:
        session.close()


def init_all_tables() -> None:
    """创建所有 ORM 表（替代各模块的 init_*_db 函数）。

    使用 Base.metadata.create_all() 自动创建所有声明式模型对应的表。
    注意：articles_fts (FTS5) 无法通过 ORM 创建，仍需手动处理。
    """
    engine = _get_engine()
    Base.metadata.create_all(engine)

    # FTS5 虚拟表：SQLite 特有，无法通过 SQLAlchemy 声明式定义
    if "sqlite" in str(engine.url):
        with engine.connect() as conn:
            conn.execute(
                text("""
                CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
                    title, summary, source,
                    tokenize='unicode61'
                )
            """)
            )
            conn.commit()

    logger.info("[industry_news_crawler] 所有 ORM 表初始化完成")


def get_db_path() -> str:
    """返回当前数据库路径（兼容旧接口）"""
    return config.DB_PATH
