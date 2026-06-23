"""代码生成器上下文 - 应用层"""

from .command_handlers import CodeGenCommandHandler
from .commands import (
    BuildCodeCommand,
    CreateGenConfigCommand,
    CreateTableCommand,
    DeleteGenConfigCommand,
    ExecuteDDLCommand,
    SyncFieldsCommand,
    UpdateGenConfigCommand,
)
from .queries import (
    GetColumnListQuery,
    GetGenConfigQuery,
    GetSelectsQuery,
    GetTableListQuery,
    ListGenHistoryQuery,
)
from .query_handlers import CodeGenQueryHandler

__all__ = [
    # 命令处理器
    "CodeGenCommandHandler",
    # 命令
    "CreateGenConfigCommand",
    "UpdateGenConfigCommand",
    "DeleteGenConfigCommand",
    "BuildCodeCommand",
    "CreateTableCommand",
    "SyncFieldsCommand",
    "ExecuteDDLCommand",
    # 查询处理器
    "CodeGenQueryHandler",
    # 查询
    "GetSelectsQuery",
    "GetTableListQuery",
    "GetColumnListQuery",
    "GetGenConfigQuery",
    "ListGenHistoryQuery",
]
