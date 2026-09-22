"""
异步基础仓储类
==============

提供通用的 CRUD 操作，供具体业务仓储继承使用。
遵循 ADR-004: PostgreSQL + SQLAlchemy 集成决策。

设计原则：
1. 泛型支持：使用 TypeVar 绑定具体 Model 类型
2. 异步优先：所有操作均为 async def
3. 事务管理：支持显式事务控制和自动提交
4. 可扩展性：子类可重写具体方法

用法：
    from backend.src.db import get_async_db
    from backend.src.shared.repositories.base import BaseRepository
    from sqlalchemy import select
    from backend.src.db.models import Strategy  # 假设的 Model

    class StrategyRepository(BaseRepository[Strategy]):
        def __init__(self):
            super().__init__(Strategy)

        async def find_by_user(self, db: AsyncSession, user_id: str):
            result = await db.execute(
                select(Strategy).where(Strategy.user_id == user_id)
            )
            return result.scalars().all()
"""

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from sqlalchemy import Column, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

# ━━━ 类型变量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ModelT = TypeVar("ModelT", bound=DeclarativeBase)


# ━━━ 结果数据类 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@dataclass
class PaginatedResult(Generic[ModelT]):
    """分页结果"""

    items: list[ModelT]
    total: int
    page: int
    page_size: int
    total_pages: int

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages

    @property
    def has_prev(self) -> bool:
        return self.page > 1


@dataclass
class CreateResult(Generic[ModelT]):
    """创建操作结果"""

    success: bool
    entity: ModelT | None = None
    error: str | None = None


@dataclass
class UpdateResult(Generic[ModelT]):
    """更新操作结果"""

    success: bool
    rows_affected: int = 0
    entity: ModelT | None = None
    not_found: bool = False
    error: str | None = None


@dataclass
class DeleteResult:
    """删除操作结果"""

    success: bool
    rows_affected: int = 0
    not_found: bool = False
    error: str | None = None


# ━━━ 基础仓储类 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class BaseRepository(Generic[ModelT]):
    """
    异步基础仓储类

    提供通用的 CRUD 操作模板方法。
    子类应继承并指定具体 Model 类型。

    泛型参数：
        ModelT: ORM Model 类型（必须继承自 DeclarativeBase）

    示例：
        class UserRepository(BaseRepository[User]):
            def __init__(self):
                super().__init__(User)
    """

    def __init__(self, model: type[ModelT]):
        """
        初始化仓储

        Args:
            model: ORM Model 类型
        """
        self._model = model
        self._pk_column = self._get_primary_key()

    def _get_primary_key(self) -> Column | None:
        """获取主键列"""
        for col in self._model.__table__.columns:
            if col.primary_key:
                return col
        return None

    @property
    def model(self) -> type[ModelT]:
        """获取 Model 类型"""
        return self._model

    # ━━━ 基础 CRUD ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_by_id(self, db: AsyncSession, id: Any) -> ModelT | None:
        """
        根据 ID 获取单条记录

        Args:
            db: 异步数据库会话
            id: 主键值

        Returns:
            实体对象，不存在返回 None
        """
        if self._pk_column is None:
            raise ValueError(f"Model {self._model.__name__} has no primary key")

        stmt = select(self._model).where(self._pk_column == id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(self, db: AsyncSession) -> list[ModelT]:
        """
        获取所有记录

        Args:
            db: 异步数据库会话

        Returns:
            所有记录列表
        """
        stmt = select(self._model)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, db: AsyncSession, **kwargs) -> ModelT:
        """
        创建新记录

        Args:
            db: 异步数据库会话
            **kwargs: 实体属性

        Returns:
            创建的实体对象
        """
        entity = self._model(**kwargs)
        db.add(entity)
        await db.flush()
        await db.refresh(entity)
        return entity

    async def update(
        self,
        db: AsyncSession,
        id: Any,
        **kwargs,
    ) -> UpdateResult[ModelT]:
        """
        更新记录

        Args:
            db: 异步数据库会话
            id: 主键值
            **kwargs: 更新的属性

        Returns:
            UpdateResult，包含更新结果
        """
        if self._pk_column is None:
            return UpdateResult(success=False, error="No primary key defined")

        # 检查是否存在
        existing = await self.get_by_id(db, id)
        if existing is None:
            return UpdateResult(success=False, not_found=True)

        # 执行更新
        stmt = update(self._model).where(self._pk_column == id).values(**kwargs)
        result = await db.execute(stmt)
        await db.flush()

        # 刷新并返回
        await db.refresh(existing)
        return UpdateResult(
            success=True,
            rows_affected=result.rowcount,
            entity=existing,
        )

    async def delete(
        self,
        db: AsyncSession,
        id: Any,
    ) -> DeleteResult:
        """
        删除记录

        Args:
            db: 异步数据库会话
            id: 主键值

        Returns:
            DeleteResult，包含删除结果
        """
        if self._pk_column is None:
            return DeleteResult(success=False, error="No primary key defined")

        # 检查是否存在
        existing = await self.get_by_id(db, id)
        if existing is None:
            return DeleteResult(success=False, not_found=True)

        # 执行删除
        stmt = delete(self._model).where(self._pk_column == id)
        result = await db.execute(stmt)
        await db.flush()

        return DeleteResult(
            success=True,
            rows_affected=result.rowcount,
        )

    async def exists(self, db: AsyncSession, id: Any) -> bool:
        """
        检查记录是否存在

        Args:
            db: 异步数据库会话
            id: 主键值

        Returns:
            是否存在
        """
        if self._pk_column is None:
            return False

        stmt = select(func.count()).select_from(self._model).where(self._pk_column == id)
        result = await db.execute(stmt)
        count = result.scalar_one()
        return count > 0

    async def count(self, db: AsyncSession) -> int:
        """
        统计记录总数

        Args:
            db: 异步数据库会话

        Returns:
            记录总数
        """
        stmt = select(func.count()).select_from(self._model)
        result = await db.execute(stmt)
        return result.scalar_one()

    # ━━━ 分页查询 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def paginate(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        order_by: Column | None = None,
        order_desc: bool = True,
        **filters,
    ) -> PaginatedResult[ModelT]:
        """
        分页查询

        Args:
            db: 异步数据库会话
            page: 页码（从 1 开始）
            page_size: 每页条数
            order_by: 排序列
            order_desc: 是否降序
            **filters: 查询条件（列名=值）

        Returns:
            PaginatedResult，分页结果
        """
        # 构建查询
        stmt = select(self._model)

        # 应用过滤条件
        for column, value in filters.items():
            if hasattr(self._model, column):
                col = getattr(self._model, column)
                if value is not None:
                    stmt = stmt.where(col == value)

        # 统计总数
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await db.execute(count_stmt)
        total = total_result.scalar_one()

        # 添加排序
        if order_by is not None:
            stmt = stmt.order_by(order_by.desc() if order_desc else order_by.asc())
        elif self._pk_column is not None:
            stmt = stmt.order_by(self._pk_column.desc() if order_desc else self._pk_column.asc())

        # 添加分页
        offset = (page - 1) * page_size
        stmt = stmt.limit(page_size).offset(offset)

        # 执行查询
        result = await db.execute(stmt)
        items = list(result.scalars().all())

        # 计算总页数
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0

        return PaginatedResult(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    # ━━━ 批量操作 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def bulk_create(
        self,
        db: AsyncSession,
        entities: list[ModelT],
    ) -> list[ModelT]:
        """
        批量创建

        Args:
            db: 异步数据库会话
            entities: 实体列表

        Returns:
            创建的实体列表
        """
        db.add_all(entities)
        await db.flush()
        for entity in entities:
            await db.refresh(entity)
        return entities

    async def bulk_delete(
        self,
        db: AsyncSession,
        ids: list[Any],
    ) -> int:
        """
        批量删除

        Args:
            db: 异步数据库会话
            ids: 主键值列表

        Returns:
            删除的记录数
        """
        if self._pk_column is None or not ids:
            return 0

        stmt = delete(self._model).where(self._pk_column.in_(ids))
        result = await db.execute(stmt)
        await db.flush()
        return result.rowcount
