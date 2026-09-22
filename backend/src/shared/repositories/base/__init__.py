"""
异步基础仓储模块
================

提供通用的异步 CRUD 操作模板。
遵循 ADR-004: PostgreSQL + SQLAlchemy 集成决策。

导出：
    BaseRepository - 通用异步仓储基类
    PaginatedResult - 分页结果
    CreateResult - 创建结果
    UpdateResult - 更新结果
    DeleteResult - 删除结果
"""

from backend.src.shared.repositories.base.async_base_repository import (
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
