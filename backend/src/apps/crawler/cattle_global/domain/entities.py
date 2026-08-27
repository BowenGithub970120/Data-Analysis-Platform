"""领域实体定义。

包含 Cattle Global 模块的核心业务实体，使用 dataclass 保持纯 Python 实现。
不依赖任何 ORM 或框架，仅表达业务概念。
"""

from dataclasses import dataclass
from datetime import datetime, timezone

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType, FetchStatus


@dataclass
class DataSource:
    """数据源实体 —— 表示一个可采集的外部数据来源。

    Attributes:
        name: 数据源唯一标识名（如 'argentina', 'brazil'）
        country: 数据所属国家/地区
        source_type: 采集方式类型
        enabled: 是否启用采集
        last_fetched: 最近一次成功采集时间
        table_count: 该数据源包含的表数量
    """

    name: str
    country: str
    source_type: DataSourceType
    enabled: bool = True
    last_fetched: datetime | None = None
    table_count: int = 0

    def disable(self) -> None:
        """停用该数据源。"""
        self.enabled = False

    def enable(self) -> None:
        """启用该数据源。"""
        self.enabled = True

    def mark_fetched(self, table_count: int = 0) -> None:
        """标记最近一次采集完成。"""
        self.last_fetched = datetime.now(timezone.utc)
        if table_count > 0:
            self.table_count = table_count


@dataclass
class FetchTask:
    """采集任务实体 —— 表示一次数据采集的执行记录。

    Attributes:
        task_id: 任务唯一标识
        source_name: 目标数据源名称
        status: 当前执行状态
        started_at: 任务启动时间
        completed_at: 任务完成时间
        rows_fetched: 成功采集的行数
        error_message: 失败时的错误信息
    """

    task_id: str
    source_name: str
    status: FetchStatus = FetchStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    rows_fetched: int = 0
    error_message: str | None = None

    def start(self) -> None:
        """标记任务开始执行。"""
        self.status = FetchStatus.RUNNING
        self.started_at = datetime.now(timezone.utc)

    def complete(self, rows_fetched: int = 0) -> None:
        """标记任务成功完成。"""
        self.status = FetchStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        self.rows_fetched = rows_fetched

    def fail(self, error_message: str) -> None:
        """标记任务执行失败。"""
        self.status = FetchStatus.FAILED
        self.completed_at = datetime.now(timezone.utc)
        self.error_message = error_message

    def skip(self, reason: str | None = None) -> None:
        """标记任务为跳过（未达更新窗口）。

        独立状态：不算成功也不算失败，避免 SKIPPED 污染成功/失败计数。
        """
        self.status = FetchStatus.SKIPPED
        self.completed_at = datetime.now(timezone.utc)
        if reason:
            self.error_message = reason


@dataclass
class CrawlCheckpoint:
    """采集检查点实体 —— 记录增量采集的断点位置。

    用于支持增量采集：记录每个数据源每张表的最后采集位置，
    下次采集时从此位置继续，避免全量重复拉取。

    Attributes:
        source_name: 数据源名称
        table_name: 表名
        last_key: 最后采集的关键字（如时间戳、自增 ID）
        last_fetched: 最后采集时间
        total_rows: 累计采集行数
        extra_state: 额外状态信息（JSON 字符串）
    """

    source_name: str
    table_name: str
    last_key: str | None = None
    last_fetched: datetime | None = None
    total_rows: int = 0
    extra_state: str | None = None  # JSON string for flexible extra state
    incremental_column: str = "date"  # 增量采集列名，各 Collector 子类可覆盖

    def update(self, last_key: str | None, rows_added: int, extra_state: str | None = None) -> None:
        """更新检查点位置。

        Args:
            last_key: 新的最后采集关键字
            rows_added: 本次新增行数
            extra_state: 可选额外状态 JSON
        """
        self.last_key = last_key
        self.last_fetched = datetime.now(timezone.utc)
        self.total_rows += rows_added
        if extra_state is not None:
            self.extra_state = extra_state


@dataclass
class FetchResult:
    """采集结果值对象 —— 描述一次采集操作的产出。

    Attributes:
        source_name: 数据源名称
        table_name: 表名
        rows_inserted: 新插入的行数
        rows_updated: 因幂等更新覆盖的行数（与 rows_inserted 分离计数，避免双重语义）
        rows_skipped: 因去重跳过的行数
        rows_errors: 解析/写入出错的行数
        duration_seconds: 耗时（秒）
        success: 是否成功
        error_message: 失败原因（R2：所有 success=False 路径必须填充，永不 None）
        http_status_code: 上游 HTTP 状态码（R2 结构化失败详情）
        exception_type: 异常类型名（R2 结构化失败详情）
        upstream_url: 上游请求 URL（R2 结构化失败详情）
    """

    source_name: str
    table_name: str
    rows_inserted: int = 0
    rows_updated: int = 0
    rows_skipped: int = 0
    rows_errors: int = 0
    duration_seconds: float = 0.0
    success: bool = True
    error_message: str | None = None
    http_status_code: int | None = None
    exception_type: str | None = None
    upstream_url: str | None = None

    @property
    def rows_total(self) -> int:
        """处理的总行数。"""
        return self.rows_inserted + self.rows_updated + self.rows_skipped + self.rows_errors

    def __bool__(self) -> bool:
        return self.success
