"""应用层：用例编排、DTO、应用服务。

协调领域对象与基础设施，实现业务用例。

导出：
- 命令: FetchSourceCommand, FetchAllCommand, StopSourceCommand
- 查询: GetSourceStatusQuery, GetAllStatusQuery, QueryDataQuery,
         GetTableSchemaQuery, ListTablesQuery, GetStatsQuery
- 处理器: FetchSourceHandler, FetchAllHandler, GetSourceStatusHandler,
           GetAllStatusHandler, QueryDataHandler, StopSourceHandler

注意：处理器在 TYPE_CHECKING 下延迟导入，避免 import application 即触发 ORM 初始化链。
实际使用时请直接 from application.handlers import ...。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from backend.src.apps.crawler.cattle_global.application.commands import (
    FetchAllCommand,
    FetchSourceCommand,
    StopSourceCommand,
)
from backend.src.apps.crawler.cattle_global.application.queries import (
    GetAllStatusQuery,
    GetSourceStatusQuery,
    GetStatsQuery,
    GetTableSchemaQuery,
    ListTablesQuery,
    QueryDataQuery,
)

if TYPE_CHECKING:
    from backend.src.apps.crawler.cattle_global.application.handlers import (  # noqa: F401
        FetchAllHandler,
        FetchSourceHandler,
        GetAllStatusHandler,
        GetSourceStatusHandler,
        QueryDataHandler,
        StopSourceHandler,
    )

__all__ = [
    # 命令
    "FetchSourceCommand",
    "FetchAllCommand",
    "StopSourceCommand",
    # 查询
    "GetSourceStatusQuery",
    "GetAllStatusQuery",
    "QueryDataQuery",
    "GetTableSchemaQuery",
    "ListTablesQuery",
    "GetStatsQuery",
    # 处理器
    "FetchSourceHandler",
    "FetchAllHandler",
    "GetSourceStatusHandler",
    "GetAllStatusHandler",
    "QueryDataHandler",
    "StopSourceHandler",
]
