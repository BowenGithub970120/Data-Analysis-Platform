"""
SQLAlchemy 数据库基础设施
========================

统一数据库连接、会话管理、Base 声明。

支持两种模式：
- 同步模式（向后兼容）：使用 engine.py 中的同步引擎
- 异步模式（ADR-004）：使用 async_engine.py 中的异步引擎

用法：
    # 同步模式（在 FastAPI 端点中，保留）
    from backend.src.db import Base, get_db, engine, init_db

    @router.get("/items")
    def list_items(db = Depends(get_db)):
        return db.query(Item).all()

    # 异步模式（新代码推荐）
    from backend.src.db import get_async_db

    @router.get("/items")
    async def list_items(db = Depends(get_async_db)):
        result = await db.execute(select(Item))
        return result.scalars().all()

    # 初始化（main.py lifespan 中调用）
    init_db()  # 建表（幂等）
"""

# 加载所有 ORM models，注册到 Base.metadata
import backend.src.db.models  # noqa: F401,E402

# 异步模式导出（ADR-004）
from backend.src.db.async_engine import (
    AsyncEngine,
    AsyncSession,
    close_async_engine,
    get_async_db,
    get_async_engine,
    get_async_session_factory,
    get_db_context,
)

# 同步模式导出（向后兼容）
from backend.src.db.engine import Base, engine, get_db, init_db

__all__ = [
    # 同步模式（向后兼容）
    "Base",
    "engine",
    "get_db",
    "init_db",
    # 异步模式（ADR-004）
    "get_async_engine",
    "get_async_session_factory",
    "close_async_engine",
    "get_async_db",
    "get_db_context",
    "AsyncSession",
    "AsyncEngine",
]
