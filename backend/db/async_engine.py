"""
异步 SQLAlchemy 引擎配置
========================

支持 PostgreSQL (asyncpg) 和 SQLite (aiosqlite) 双轨模式。

使用方式：
    from backend.db.async_engine import get_async_engine, get_async_session_factory

架构说明：
    - create_async_engine() 创建异步引擎
    - async_sessionmaker() 创建会话工厂
    - 每个请求通过 Depends(get_async_db) 获取独立会话

环境变量：
    DATABASE_URL - 数据库连接 URL（支持 postgresql+asyncpg:// 或 sqlite+aiosqlite://）
    DATABASE_POOL_SIZE - 连接池大小（默认 10）
    DATABASE_MAX_OVERFLOW - 最大溢出连接数（默认 20）
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.core.config import settings

logger = logging.getLogger(__name__)

# ━━━ 单例引擎实例 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_async_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None


def _build_async_url(url: str) -> str:
    """
    确保 URL 使用正确的异步驱动

    - postgresql:// → postgresql+asyncpg://
    - sqlite:// → sqlite+aiosqlite://
    """
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif url.startswith("sqlite://"):
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)
    return url


def get_async_engine() -> AsyncEngine:
    """
    获取或创建异步引擎（单例模式）

    Returns:
        AsyncEngine: 配置好的异步数据库引擎
    """
    global _async_engine

    if _async_engine is None:
        # 构建正确的异步 URL
        async_url = _build_async_url(settings.DATABASE_URL)

        # 根据数据库类型选择配置
        if async_url.startswith("postgresql"):
            pool_config = {
                "echo": settings.DEBUG,
                "pool_pre_ping": True,
                "pool_recycle": settings.DATABASE_POOL_RECYCLE,
                "pool_timeout": settings.DATABASE_POOL_TIMEOUT,
                "pool_size": settings.DATABASE_POOL_SIZE,
                "max_overflow": settings.DATABASE_MAX_OVERFLOW,
            }
            logger.info(
                f"[AsyncDB] PostgreSQL pool: size={pool_config['pool_size']}, "
                f"overflow={pool_config['max_overflow']}, timeout=30s"
            )
        elif async_url.startswith("sqlite"):
            pool_config = {
                "echo": settings.DEBUG,
                "pool_pre_ping": True,
                "connect_args": {"check_same_thread": False},
            }
            logger.info("[AsyncDB] Using SQLite with NullPool")
        else:
            # 其他数据库（MySQL 等）
            pool_config = {
                "echo": settings.DEBUG,
                "pool_pre_ping": True,
            }

        logger.info(f"[AsyncDB] Creating async engine: {async_url.split('@')[-1] if '@' in async_url else async_url}")

        _async_engine = create_async_engine(async_url, **pool_config)

    return _async_engine


def get_async_session_factory() -> async_sessionmaker[AsyncSession]:
    """
    获取或创建异步会话工厂（单例模式）

    Returns:
        async_sessionmaker: 配置好的异步会话工厂
    """
    global _async_session_factory

    if _async_session_factory is None:
        engine = get_async_engine()
        _async_session_factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
        logger.debug("[AsyncDB] Async session factory initialized")

    return _async_session_factory


async def close_async_engine() -> None:
    """
    关闭异步引擎（应用生命周期结束时调用）

    在 lifespan 或 shutdown 事件中调用，确保所有连接正确关闭。
    """
    global _async_engine, _async_session_factory

    if _async_engine is not None:
        logger.info("[AsyncDB] Disposing async engine")
        await _async_engine.dispose()
        _async_engine = None
        _async_session_factory = None


# ━━━ 连接池状态 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_async_pool_stats() -> dict:
    """获取异步连接池统计信息"""
    if _async_engine is None:
        return {"status": "not_initialized"}

    pool = _async_engine.pool
    if hasattr(pool, "size") and callable(pool.size):
        return {
            "status": "ok",
            "pool_type": type(pool).__name__,
            "pool_size": pool.size(),
            "checked_in": pool.checkedin(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
        }
    return {
        "status": "ok",
        "pool_type": type(pool).__name__,
        "note": "非 QueuePool，无详细统计",
    }


# ━━━ FastAPI 依赖注入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI 依赖注入：每个请求一个独立异步会话

    用法：
        from fastapi import Depends
        from backend.db.async_engine import get_async_db

        @router.get("/items")
        async def get_items(db: AsyncSession = Depends(get_async_db)):
            result = await db.execute(select(Item))
            return result.scalars().all()

    注意：
        - 会话在请求结束时自动关闭
        - 如需手动控制事务，请使用 @asynccontextmanager 包装
    """
    factory = get_async_session_factory()
    async with factory() as session:
        try:
            yield session
        finally:
            await session.close()


# ━━━ 上下文管理器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """
    非 HTTP 上下文使用的异步会话上下文管理器

    用法（后台任务、脚本等）：
        from backend.db.async_engine import get_db_context

        async def background_task():
            async with get_db_context() as db:
                result = await db.execute(select(Strategy))
                ...

    注意：
        - 自动提交事务
        - 异常时自动回滚
    """
    factory = get_async_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception as _exc:
            logger.exception("Suppressed error in async_engine")
            await session.rollback()
            raise


# ━━━ 导入兼容 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 支持 from backend.db.async_engine import AsyncSession
__all__ = [
    "AsyncEngine",
    "AsyncSession",
    "async_sessionmaker",
    "get_async_engine",
    "get_async_session_factory",
    "get_async_pool_stats",
    "close_async_engine",
    "get_async_db",
    "get_db_context",
]

# 兼容旧代码导入方式
