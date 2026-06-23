"""数据中心上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class DataSourceType(str, Enum):
    """数据源类型枚举"""

    MYSQL = "mysql"
    POSTGRESQL = "postgresql"
    SQLITE = "sqlite"
    SQLSERVER = "sqlserver"
    ORACLE = "oracle"
    MONGODB = "mongodb"
    REDIS = "redis"
    API = "api"
    CSV = "csv"
    EXCEL = "excel"


class SyncStatus(str, Enum):
    """同步状态枚举"""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TableStatus(str, Enum):
    """表状态枚举"""

    ACTIVE = "active"
    ARCHIVED = "archived"
    DROPPED = "dropped"


@dataclass
class DataSource:
    """
    数据源聚合根

    代表一个外部数据源连接。

    Attributes:
        id: 数据源ID
        name: 数据源名称
        type: 数据源类型
        config: 数据源配置（值对象）
        description: 描述
        owner_id: 创建者ID
        is_active: 是否激活
        last_sync_time: 最后同步时间
        create_time: 创建时间
        update_time: 更新时间
    """

    id: str | None = None
    name: str = ""
    type: DataSourceType = DataSourceType.MYSQL
    config: dict[str, Any] = field(default_factory=dict)
    description: str = ""
    owner_id: str = ""
    is_active: bool = True
    last_sync_time: datetime | None = None
    create_time: datetime = field(default_factory=datetime.now)
    update_time: datetime = field(default_factory=datetime.now)

    def update_config(self, config: dict[str, Any]) -> None:
        """更新数据源配置"""
        self.config = config
        self.update_time = datetime.now()

    def activate(self) -> None:
        """激活数据源"""
        self.is_active = True
        self.update_time = datetime.now()

    def deactivate(self) -> None:
        """停用数据源"""
        self.is_active = False
        self.update_time = datetime.now()

    def update_last_sync_time(self) -> None:
        """更新最后同步时间"""
        self.last_sync_time = datetime.now()
        self.update_time = datetime.now()

    def is_mysql(self) -> bool:
        """是否为 MySQL 数据源"""
        return self.type == DataSourceType.MYSQL

    def is_postgresql(self) -> bool:
        """是否为 PostgreSQL 数据源"""
        return self.type == DataSourceType.POSTGRESQL

    def is_api(self) -> bool:
        """是否为 API 数据源"""
        return self.type == DataSourceType.API

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type.value if isinstance(self.type, Enum) else self.type,
            "config": self.config,
            "description": self.description,
            "ownerId": self.owner_id,
            "isActive": self.is_active,
            "lastSyncTime": self.last_sync_time.isoformat() if self.last_sync_time else None,
            "createTime": self.create_time.isoformat(),
            "updateTime": self.update_time.isoformat(),
        }


@dataclass
class DataTable:
    """
    数据表实体

    代表数据源中的一张表。

    Attributes:
        id: 表ID
        source_id: 所属数据源ID
        name: 表名
        schema_name: 模式名（数据库专用）
        columns: 列定义
        row_count: 行数
        size_bytes: 大小（字节）
        status: 表状态
        last_analyzed: 最后分析时间
        create_time: 创建时间
        update_time: 更新时间
    """

    id: str | None = None
    source_id: str = ""
    name: str = ""
    schema_name: str = ""
    columns: list[dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    size_bytes: int = 0
    status: TableStatus = TableStatus.ACTIVE
    last_analyzed: datetime | None = None
    create_time: datetime = field(default_factory=datetime.now)
    update_time: datetime = field(default_factory=datetime.now)

    def update_columns(self, columns: list[dict[str, Any]]) -> None:
        """更新列定义"""
        self.columns = columns
        self.update_time = datetime.now()

    def update_stats(self, row_count: int, size_bytes: int) -> None:
        """更新表统计信息"""
        self.row_count = row_count
        self.size_bytes = size_bytes
        self.update_time = datetime.now()

    def archive(self) -> None:
        """归档表"""
        self.status = TableStatus.ARCHIVED
        self.update_time = datetime.now()

    def drop(self) -> None:
        """标记表为已删除"""
        self.status = TableStatus.DROPPED
        self.update_time = datetime.now()

    def get_column_names(self) -> list[str]:
        """获取列名列表"""
        return [col.get("name", "") for col in self.columns]

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "sourceId": self.source_id,
            "name": self.name,
            "schemaName": self.schema_name,
            "columns": self.columns,
            "rowCount": self.row_count,
            "sizeBytes": self.size_bytes,
            "status": self.status.value if isinstance(self.status, Enum) else self.status,
            "lastAnalyzed": self.last_analyzed.isoformat() if self.last_analyzed else None,
            "createTime": self.create_time.isoformat(),
            "updateTime": self.update_time.isoformat(),
        }


@dataclass
class DataSyncTask:
    """
    数据同步任务实体

    代表一次数据同步任务。

    Attributes:
        id: 任务ID
        source_id: 数据源ID
        table_name: 表名
        sync_config: 同步配置（值对象）
        status: 同步状态
        records_synced: 已同步记录数
        error_message: 错误信息
        start_time: 开始时间
        end_time: 结束时间
        create_time: 创建时间
        update_time: 更新时间
    """

    id: str | None = None
    source_id: str = ""
    table_name: str = ""
    sync_config: dict[str, Any] = field(default_factory=dict)
    status: SyncStatus = SyncStatus.PENDING
    records_synced: int = 0
    error_message: str = ""
    start_time: datetime | None = None
    end_time: datetime | None = None
    create_time: datetime = field(default_factory=datetime.now)
    update_time: datetime = field(default_factory=datetime.now)

    def start(self) -> None:
        """开始同步任务"""
        self.status = SyncStatus.RUNNING
        self.start_time = datetime.now()
        self.update_time = datetime.now()

    def complete(self, records_synced: int) -> None:
        """完成同步任务"""
        self.status = SyncStatus.SUCCESS
        self.records_synced = records_synced
        self.end_time = datetime.now()
        self.update_time = datetime.now()

    def fail(self, error_message: str) -> None:
        """标记任务失败"""
        self.status = SyncStatus.FAILED
        self.error_message = error_message
        self.end_time = datetime.now()
        self.update_time = datetime.now()

    def cancel(self) -> None:
        """取消任务"""
        self.status = SyncStatus.CANCELLED
        self.end_time = datetime.now()
        self.update_time = datetime.now()

    def is_running(self) -> bool:
        """任务是否正在运行"""
        return self.status == SyncStatus.RUNNING

    def is_completed(self) -> bool:
        """任务是否已完成"""
        return self.status in (SyncStatus.SUCCESS, SyncStatus.FAILED, SyncStatus.CANCELLED)

    def get_duration_seconds(self) -> float | None:
        """获取任务执行时长（秒）"""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "sourceId": self.source_id,
            "tableName": self.table_name,
            "syncConfig": self.sync_config,
            "status": self.status.value if isinstance(self.status, Enum) else self.status,
            "recordsSynced": self.records_synced,
            "errorMessage": self.error_message,
            "startTime": self.start_time.isoformat() if self.start_time else None,
            "endTime": self.end_time.isoformat() if self.end_time else None,
            "createTime": self.create_time.isoformat(),
            "updateTime": self.update_time.isoformat(),
        }
