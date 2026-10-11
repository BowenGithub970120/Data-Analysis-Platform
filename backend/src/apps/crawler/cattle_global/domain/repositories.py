"""领域仓储接口（抽象基类）。

定义数据访问契约，不依赖具体 ORM 或数据库实现。
基础设施层负责提供具体实现。
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from backend.src.apps.crawler.cattle_global.domain.entities import CrawlCheckpoint, DataSource, FetchTask
from backend.src.apps.crawler.cattle_global.domain.value_objects import CrawlLogStatus


class DataSourceRepository(ABC):
    """数据源仓储接口。"""

    @abstractmethod
    async def get_by_name(self, name: str) -> DataSource | None:
        """按名称获取数据源。

        Args:
            name: 数据源唯一名称

        Returns:
            DataSource 或 None
        """
        ...

    @abstractmethod
    async def get_all(self) -> list[DataSource]:
        """获取所有已注册数据源。

        Returns:
            数据源实体列表
        """
        ...

    @abstractmethod
    async def save(self, source: DataSource) -> None:
        """保存（新增或更新）数据源。

        Args:
            source: 数据源实体
        """
        ...


class FetchTaskRepository(ABC):
    """采集任务仓储接口。"""

    @abstractmethod
    async def get_by_id(self, task_id: str) -> FetchTask | None:
        """按 ID 获取采集任务。

        Args:
            task_id: 任务唯一标识

        Returns:
            FetchTask 或 None
        """
        ...

    @abstractmethod
    async def get_by_source(self, source_name: str, limit: int = 50) -> list[FetchTask]:
        """获取指定数据源的最近采集任务。

        Args:
            source_name: 数据源名称
            limit: 返回条数上限

        Returns:
            采集任务列表（按时间倒序）
        """
        ...

    @abstractmethod
    async def save(self, task: FetchTask) -> None:
        """保存采集任务记录。

        Args:
            task: 采集任务实体
        """
        ...


class CrawlCheckpointRepository(ABC):
    """采集检查点仓储接口。"""

    @abstractmethod
    async def get(self, source_name: str, table_name: str) -> CrawlCheckpoint | None:
        """获取指定数据源 + 表的检查点。

        Args:
            source_name: 数据源名称
            table_name: 表名

        Returns:
            CrawlCheckpoint 或 None
        """
        ...

    @abstractmethod
    async def save(self, checkpoint: CrawlCheckpoint) -> None:
        """保存检查点。

        Args:
            checkpoint: 检查点实体
        """
        ...

    @abstractmethod
    async def list_by_source(self, source_name: str) -> list[CrawlCheckpoint]:
        """列出指定数据源的所有检查点。

        Args:
            source_name: 数据源名称

        Returns:
            检查点列表
        """
        ...


class DataQueryRepository(ABC):
    """数据查询仓储接口 —— 用于前端查询已采集的数据。"""

    @abstractmethod
    async def query_table(
        self,
        source_name: str,
        table_name: str,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """分页查询指定表的数据。

        Args:
            source_name: 数据源名称
            table_name: 表名
            filters: 列过滤条件
            page: 页码（从 1 开始）
            page_size: 每页条数

        Returns:
            {"rows": [...], "total": int, "page": int, "page_size": int}
        """
        ...

    @abstractmethod
    async def get_table_schema(self, source_name: str, table_name: str) -> dict[str, Any]:
        """获取表结构（列名 + 类型）。

        Args:
            source_name: 数据源名称
            table_name: 表名

        Returns:
            {"columns": [{"name": str, "type": str}, ...], "row_count": int}
        """
        ...

    @abstractmethod
    async def list_tables(self, source_name: str | None = None) -> list[dict[str, Any]]:
        """列出所有表（可按数据源过滤）。

        Args:
            source_name: 可选数据源名称过滤

        Returns:
            [{"source": str, "table": str, "row_count": int}, ...]
        """
        ...

    @abstractmethod
    async def get_stats(self, source_name: str | None = None) -> dict[str, Any]:
        """获取数据统计概览。

        Args:
            source_name: 可选数据源名称过滤

        Returns:
            {"total_sources": int, "total_tables": int, "total_rows": int,
             "last_updated": str | None}
        """
        ...

    @abstractmethod
    def get_db_path(self, source_name: str) -> str:
        """获取数据源对应的 SQLite 数据库文件路径。

        Args:
            source_name: 数据源名称

        Returns:
            数据库文件的绝对路径

        Raises:
            ValueError: 数据源不存在或未配置路径
        """
        ...


class CrawlLogRepository(ABC):
    """采集日志仓储接口 —— 记录采集结果与健康状态。

    领域层定义契约，基础设施层负责具体实现（SQLAlchemy / 内存 / 其他）。
    """

    @abstractmethod
    async def save_log(
        self,
        source_name: str,
        table_name: str = "all",
        status: CrawlLogStatus = CrawlLogStatus.SUCCESS,
        rows_inserted: int = 0,
        error_message: str | None = None,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        level: str = "INFO",
        duration_ms: int | None = None,
    ) -> None:
        """保存一条采集日志。

        Args:
            source_name: 数据源名称
            table_name: 表名
            status: 采集状态（领域枚举）
            rows_inserted: 本次插入行数
            error_message: 错误信息
            started_at: 采集开始时间
            completed_at: 采集完成时间
            level: 日志级别 (INFO/WARN/ERROR)
            duration_ms: 采集耗时（毫秒）
        """
        ...
