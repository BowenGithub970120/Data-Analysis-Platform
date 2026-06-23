"""数据中心上下文 - API Schemas"""

from typing import Any

from pydantic import BaseModel, Field

# ── 数据源 Schemas ──────────────────────────────────────────────────────────


class DataSourceCreate(BaseModel):
    """创建数据源请求"""

    name: str = Field(..., description="数据源名称")
    type: str = Field(..., description="数据源类型")
    config: dict[str, Any] = Field(default_factory=dict, description="数据源配置")
    description: str = Field(default="", description="描述")


class DataSourceUpdate(BaseModel):
    """更新数据源请求"""

    name: str | None = None
    type: str | None = None
    config: dict[str, Any] | None = None
    description: str | None = None
    isActive: bool | None = None


class DataSourceResponse(BaseModel):
    """数据源响应"""

    id: str
    name: str
    type: str
    config: dict[str, Any]
    description: str
    ownerId: str
    isActive: bool
    lastSyncTime: str | None = None
    createTime: str
    updateTime: str


class DataSourceListResponse(BaseModel):
    """数据源列表响应"""

    data: list[DataSourceResponse]
    total: int
    success: bool = True


# ── 数据表 Schemas ───────────────────────────────────────────────────────────


class DataTableCreate(BaseModel):
    """创建数据表记录请求"""

    name: str = Field(..., description="表名")
    schemaName: str = Field(default="", description="模式名")
    columns: list[dict[str, Any]] = Field(default_factory=list, description="列定义")
    rowCount: int = Field(default=0, description="行数")
    sizeBytes: int = Field(default=0, description="大小（字节）")


class DataTableUpdate(BaseModel):
    """更新数据表请求"""

    columns: list[dict[str, Any]] | None = None
    rowCount: int | None = None
    sizeBytes: int | None = None
    status: str | None = None


class DataTableResponse(BaseModel):
    """数据表响应"""

    id: str
    sourceId: str
    name: str
    schemaName: str
    columns: list[dict[str, Any]]
    rowCount: int
    sizeBytes: int
    status: str
    lastAnalyzed: str | None = None
    createTime: str
    updateTime: str


class DataTableListResponse(BaseModel):
    """数据表列表响应"""

    data: list[DataTableResponse]
    total: int
    success: bool = True


# ── 同步任务 Schemas ─────────────────────────────────────────────────────────


class SyncTaskCreate(BaseModel):
    """创建同步任务请求"""

    sourceId: str = Field(..., description="数据源ID")
    tableName: str = Field(..., description="表名")
    syncConfig: dict[str, Any] = Field(default_factory=dict, description="同步配置")


class SyncTaskUpdate(BaseModel):
    """更新同步任务请求"""

    status: str | None = None
    recordsSynced: int | None = None
    errorMessage: str | None = None
    startTime: str | None = None
    endTime: str | None = None


class SyncTaskResponse(BaseModel):
    """同步任务响应"""

    id: str
    sourceId: str
    tableName: str
    syncConfig: dict[str, Any]
    status: str
    recordsSynced: int
    errorMessage: str
    startTime: str | None = None
    endTime: str | None = None
    createTime: str
    updateTime: str


class SyncTaskListResponse(BaseModel):
    """同步任务列表响应"""

    data: list[SyncTaskResponse]
    total: int
    success: bool = True


class SyncTaskStatsResponse(BaseModel):
    """同步任务统计响应"""

    total: int
    statusCounts: dict[str, int]
