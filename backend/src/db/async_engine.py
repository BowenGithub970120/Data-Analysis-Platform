"""
异步 SQLAlchemy 引擎配置
========================

支持 PostgreSQL (asyncpg) 和 SQLite (aiosqlite) 双轨模式。

使用方式：
    from backend.src.db.async_engine import get_async_engine, get_async_session_factory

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

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

# ━━━ 单例引擎实例 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_async_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None

# ━━━ 多数据库异步引擎缓存 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 用于支持独立 SQLite 数据库的异步引擎（如 shipping_freight.db）
_multi_async_engines: dict[str, AsyncEngine] = {}
_multi_async_factories: dict[str, async_sessionmaker[AsyncSession]] = {}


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

    # 关闭所有多数据库引擎
    for db_path, engine in _multi_async_engines.items():
        logger.info("[AsyncDB] Disposing multi-db engine: %s", db_path)
        await engine.dispose()
    _multi_async_engines.clear()
    _multi_async_factories.clear()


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


def _get_or_create_async_engine_for_db(db_path: str) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """为指定数据库路径获取或创建异步引擎和会话工厂。

    使用多数据库缓存字典，每个独立 SQLite 文件一个引擎实例。

    Args:
        db_path: 数据库文件路径（如 "/path/to/shipping_freight.db"）

    Returns:
        (AsyncEngine, async_sessionmaker) 元组
    """
    if db_path not in _multi_async_engines:
        async_url = f"sqlite+aiosqlite:///{db_path}"
        engine = create_async_engine(
            async_url,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            connect_args={"check_same_thread": False},
        )
        factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
        _multi_async_engines[db_path] = engine
        _multi_async_factories[db_path] = factory
        logger.info("[AsyncDB] 已创建独立异步引擎: %s", db_path)

    return _multi_async_engines[db_path], _multi_async_factories[db_path]


async def get_async_db(db_name: str = "") -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI 依赖注入：每个请求一个独立异步会话。

    支持多数据库：
    - 不传 db_name：使用默认主数据库（settings.DATABASE_URL）
    - 传入 db_name：查找 settings.DB_PATH_XXX 属性获取独立 SQLite 路径

    用法：
        from fastapi import Depends
        from backend.src.db.async_engine import get_async_db

        # 默认数据库
        @router.get("/items")
        async def get_items(db: AsyncSession = Depends(get_async_db)):
            ...

        # 指定独立数据库
        @router.get("/shipping/routes")
        async def get_routes(db: AsyncSession = Depends(lambda: get_async_db("shipping_freight"))):
            ...

    注意：
        - 会话在请求结束时自动关闭
        - 如需手动控制事务，请使用 @asynccontextmanager 包装
    """
    if db_name:
        # 使用独立数据库（如 shipping_freight）
        attr_name = f"DB_PATH_{db_name.upper()}"
        db_path = getattr(settings, attr_name, None)
        if db_path is None:
            logger.error("[AsyncDB] 未找到数据库配置: %s (attr=%s)", db_name, attr_name)
            raise ValueError(f"未知数据库: {db_name}")

        # 确保路径是 Path 对象
        from pathlib import Path as _Path

        db_path_str = str(db_path) if isinstance(db_path, _Path) else db_path
        db_path_obj = _Path(db_path_str)
        db_path_obj.parent.mkdir(parents=True, exist_ok=True)

        engine, factory = _get_or_create_async_engine_for_db(db_path_str)
        async with factory() as session:
            try:
                yield session
            finally:
                await session.close()
    else:
        # 默认主数据库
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
        from backend.src.db.async_engine import get_db_context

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

# 支持 from backend.src.db.async_engine import AsyncSession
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
