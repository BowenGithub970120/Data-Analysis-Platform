"""数据中心上下文 - CQRS 命令"""

from dataclasses import dataclass
from typing import Any


@dataclass
class CreateDataSourceCommand:
    """创建数据源命令"""

    owner_id: str
    name: str
    type: str
    config: dict[str, Any]
    description: str = ""


@dataclass
class UpdateDataSourceCommand:
    """更新数据源命令"""

    source_id: str
    owner_id: str
    request_user_id: str
    is_admin: bool
    name: str | None = None
    type: str | None = None
    config: dict[str, Any] | None = None
    description: str | None = None
    is_active: bool | None = None


@dataclass
class DeleteDataSourceCommand:
    """删除数据源命令"""

    source_id: str
    owner_id: str
    request_user_id: str
    is_admin: bool


@dataclass
class ActivateDataSourceCommand:
    """激活数据源命令"""

    source_id: str
    request_user_id: str


@dataclass
class DeactivateDataSourceCommand:
    """停用数据源命令"""

    source_id: str
    request_user_id: str


@dataclass
class CreateDataTableCommand:
    """创建数据表记录命令"""

    source_id: str
    name: str
    schema_name: str = ""
    columns: list[dict[str, Any]] = None
    row_count: int = 0
    size_bytes: int = 0


@dataclass
class UpdateDataTableCommand:
    """更新数据表命令"""

    table_id: str
    columns: list[dict[str, Any]] | None = None
    row_count: int | None = None
    size_bytes: int | None = None
    status: str | None = None


@dataclass
class DeleteDataTableCommand:
    """删除数据表记录命令"""

    table_id: str
    source_id: str


@dataclass
class CreateSyncTaskCommand:
    """创建同步任务命令"""

    source_id: str
    table_name: str
    sync_config: dict[str, Any]


@dataclass
class UpdateSyncTaskCommand:
    """更新同步任务命令"""

    task_id: str
    status: str | None = None
    records_synced: int | None = None
    error_message: str | None = None
    start_time: str | None = None
    end_time: str | None = None


@dataclass
class DeleteSyncTaskCommand:
    """删除同步任务命令"""

    task_id: str


@dataclass
class StartSyncTaskCommand:
    """开始同步任务命令"""

    task_id: str


@dataclass
class CompleteSyncTaskCommand:
    """完成同步任务命令"""

    task_id: str
    records_synced: int


@dataclass
class FailSyncTaskCommand:
    """标记同步任务失败命令"""

    task_id: str
    error_message: str
