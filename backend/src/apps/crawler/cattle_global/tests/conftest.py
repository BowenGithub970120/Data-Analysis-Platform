"""Cattle Global DDD 模块 —— 测试 fixtures。

提供 in-memory SQLite 引擎、测试会话、mock 配置等。
"""

from __future__ import annotations

import logging
from collections.abc import Generator

import pytest
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend.src.db.base import Base
from backend.src.shared.core import config as cfg_mod

# 抑制 SQLAlchemy 日志噪音
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


@pytest.fixture(scope="function")
def engine() -> Generator[Engine, None, None]:
    """创建 in-memory SQLite 引擎，测试结束后销毁。

    每个测试函数获得独立的引擎实例，确保隔离性。
    """
    eng = create_engine("sqlite:///:memory:", echo=False)

    @event.listens_for(eng, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        """启用 WAL 模式 + 外键约束。"""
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
    # 在 engine 连接上创建所有表
    Base.metadata.create_all(bind=engine)

    SessionLocal = sessionmaker(bind=engine)
    sess = SessionLocal()

    yield sess

    sess.rollback()
    sess.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def mock_settings(monkeypatch):
    """Mock 配置 —— 指向测试用临时路径。"""
    monkeypatch.setattr(cfg_mod.settings, "DEBUG", True)
    monkeypatch.setattr(cfg_mod.settings, "LOG_LEVEL", "DEBUG")
    return cfg_mod.settings
