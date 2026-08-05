"""Cattle Global API —— Pydantic v2 请求/响应 DTO。

遵循项目现有约定：camelCase 字段命名（如 publishTime、sourceType）。
"""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 统一 API 响应格式（P1-1）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """统一 API 响应格式。

    所有 Cattle Global 端点必须使用此格式包裹返回值。

    Fields:
        success: 请求是否成功
        data: 响应数据（泛型）
        error: 错误信息（仅 success=False 时有值）
    """

    success: bool = True
    data: T | None = None
    error: str | None = None


class PaginatedData(BaseModel):
    """分页数据容器。

    用于 /data/{source}/{table} 端点的分页响应。
    """

    rows: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 50


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源状态
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TableStatusItem(BaseModel):
    """单表状态。"""

    table: str = ""
    rows: int = 0
    lastFetched: str | None = Field(default=None, alias="last_fetched")


class SourceStatusResponse(BaseModel):
    """单数据源状态响应。

    兼容后端服务返回的 snake_case 字典（source_type, last_fetched, table_count, total_rows）。
    """

    model_config = ConfigDict(populate_by_name=True)

    source: str = ""
    country: str = ""
    sourceType: str = Field(default="", alias="source_type")
    enabled: bool = True
    lastFetched: str | None = Field(default=None, alias="last_fetched")
    tableCount: int = Field(default=0, alias="table_count")
    totalRows: int = Field(default=0, alias="total_rows")
    status: str = "idle"
    tables: list[TableStatusItem] = Field(default_factory=list)
    error: str | None = None


class AllStatusResponse(BaseModel):
    """所有数据源状态响应。"""

    success: bool = True
    data: list[SourceStatusResponse] = Field(default_factory=list)
    total: int = 0
    error: str | None = None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 采集
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class FetchSourceRequest(BaseModel):
    """采集单个数据源请求。

    注：source_name 已作为路径参数传递（POST /fetch/{source_name}），
    body 中的 sourceName 字段冗余，故设为可选（带默认值）以保持向后兼容。
    """

    sourceName: str = ""
    fullRefresh: bool = False


class FetchAllRequest(BaseModel):
    """批量采集请求。"""

    sourceNames: list[str] = Field(default_factory=list)
    fullRefresh: bool = False


class FetchTaskItem(BaseModel):
    """采集任务条目。"""

    sourceName: str = ""
    status: str = "pending"
    rowsFetched: int = 0
    error: str | None = None


class FetchSourceResponse(BaseModel):
    """单个采集响应。"""

    success: bool = False
    taskId: str = ""
    sourceName: str = ""
    status: str = "pending"
    rowsFetched: int = 0
    error: str | None = None


class FetchAllResponse(BaseModel):
    """批量采集响应。"""

    success: bool = False
    total: int = 0
    succeeded: int = 0
    failed: int = 0
    tasks: list[FetchTaskItem] = Field(default_factory=list)
    error: str | None = None


class StopSourceRequest(BaseModel):
    """停止采集请求。"""

    sourceName: str


class StopSourceResponse(BaseModel):
    """停止采集响应。"""

    success: bool = True
    message: str = ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据查询
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class QueryDataResponse(BaseModel):
    """数据查询响应。"""

    rows: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    pageSize: int = 50
    error: str | None = None


class TableSchemaColumn(BaseModel):
    """表结构列定义。"""

    name: str = ""
    type: str = ""


class TableSchemaResponse(BaseModel):
    """表结构响应。"""

    columns: list[TableSchemaColumn] = Field(default_factory=list)
    rowCount: int = 0
    error: str | None = None


class TableListItem(BaseModel):
    """表列表条目。"""

    source: str = ""
    table: str = ""
    fullName: str = ""
    rowCount: int = 0


class ListTablesResponse(BaseModel):
    """表列表响应。"""

    tables: list[TableListItem] = Field(default_factory=list)
    total: int = 0
    error: str | None = None


class StatsResponse(BaseModel):
    """统计概览响应。"""

    totalSources: int = 0
    totalTables: int = 0
    totalRows: int = 0
    lastUpdated: str | None = None
    error: str | None = None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WebSocket 消息
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class WSProgressMessage(BaseModel):
    """WebSocket 进度推送消息。"""

    type: str = "progress"  # "progress" | "completed" | "error"
    sourceName: str = ""
    status: str = ""
    message: str = ""
    timestamp: str = ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 采集日志（2026-07-10 新增，迁移前端爬虫控制台）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class CrawlLogItem(BaseModel):
    """单条采集日志条目。"""

    id: int = 0
    sourceName: str = ""
    tableName: str = ""
    status: str = ""
    rowsInserted: int = 0
    startedAt: str | None = None
    completedAt: str | None = None
    errorMessage: str | None = None
    # P1-6: 结构化日志增强字段
    level: str | None = None
    traceId: str | None = None
    durationMs: int | None = None
    httpStatusCode: int | None = None


class CrawlLogsResponse(BaseModel):
    """采集日志列表响应。

    返回结构：
    {
      "sourceName": "brazil",
      "logs": [...],   # 按 startedAt 降序
      "total": 12
    }
    """

    sourceName: str = ""
    logs: list[CrawlLogItem] = Field(default_factory=list)
    total: int = 0


class CrawlLogsClearResponse(BaseModel):
    """采集日志清空响应。"""

    sourceName: str = ""
    deleted: int = 0
    success: bool = True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4 个采样接口响应（CP2 T03）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SampleResponse(BaseModel):
    """4 国大表采样接口的统一定义。

    返回结构（架构 §4.2 + 7.1）：
    {
      "data": [...],          # 采样行（dict 数组）
      "total": 12345,         # 全表总行数
      "sampleNote": "...",    # 切片/TopN 描述
      "aggregated": {...}     # 可选，采样外的汇总值
    }
    """

    data: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    sampleNote: str = ""
    aggregated: dict[str, Any] | None = None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Fire-and-forget 模式：一键采集全部（2026-07-11 新增）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SourceProgressSchema(BaseModel):
    """单个数据源的采集进度（API 响应用）。

    对应 JobState.sources 中的 SourceProgress dataclass，
    但以 Pydantic model 暴露给 API 层。
    """

    sourceName: str = ""
    status: str = ""  # "running" | "completed" | "failed"
    message: str = ""
    timestamp: str = ""


class FetchAllStartResponse(BaseModel):
    """POST /fetch-all fire-and-forget 响应。

    创建后台采集任务后立即返回，不等待完成。
    """

    status: str = ""  # "started"
    jobId: str = ""
    totalSources: int = 0
    message: str = ""


class JobStatusResponse(BaseModel):
    """GET /fetch-all/status/{job_id} 响应。

    前端通过轮询此端点获取实时采集进度。
    """

    jobId: str = ""
    status: str = ""  # "running" | "completed"
    total: int = 0
    succeeded: int = 0
    failed: int = 0
    completed: int = 0
    startedAt: str = ""
    completedAt: str = ""
    sources: list[SourceProgressSchema] = Field(default_factory=list)
