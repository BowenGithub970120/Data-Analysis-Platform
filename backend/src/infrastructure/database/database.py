"""数据库连接管理"""

import logging
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

logger = logging.getLogger(__name__)

Base = declarative_base()


class Database:
    """
    数据库连接管理

    使用异步 SQLAlchemy 进行数据库操作。
    """

    def __init__(self, url: str, echo: bool = False, pool_size: int = 5, max_overflow: int = 10):
        self.url = url
        self.engine = create_async_engine(
            url,
            echo=echo,
            pool_size=pool_size,
            max_overflow=max_overflow,
        )
        self._session_factory = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """获取数据库会话"""
        async with self._session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception as _exc:
                logger.exception("Database session error [%s]: %s", type(_exc).__name__, _exc)
                await session.rollback()
                raise

    async def create_tables(self):
        """创建所有表"""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def drop_tables(self):
        """删除所有表"""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    async def close(self):
        """关闭数据库连接"""
        await self.engine.dispose()


# 全局数据库实例
_db: Database | None = None


def init_db(url: str, **kwargs) -> Database:
    """初始化数据库"""
    global _db
    _db = Database(url, **kwargs)
    return _db


def get_db() -> Database:
    """获取数据库实例"""
    if _db is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _db
