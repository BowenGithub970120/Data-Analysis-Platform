"""
backend.repositories — 数据访问层
===============================

包含：
- base/async_base_repository.py - 异步基础仓储类
- market/ - 市场域仓储
- strategy/ - 策略域仓储（Phase 3）

设计原则：
1. 单一职责：每个仓储只负责一个聚合根
2. 依赖注入：仓储通过 Service 层注入
3. 异步优先：新代码使用异步仓储

使用方式：
    from backend.repositories.base import BaseRepository

    class StrategyRepository(BaseRepository[Strategy]):
        def __init__(self):
            super().__init__(Strategy)

        async def find_by_user(self, db: AsyncSession, user_id: str):
            ...
"""

from backend.repositories.base import (
    BaseRepository,
    CreateResult,
    DeleteResult,
    PaginatedResult,
    UpdateResult,
)

__all__ = [
    "BaseRepository",
    "PaginatedResult",
    "CreateResult",
    "UpdateResult",
    "DeleteResult",
]
