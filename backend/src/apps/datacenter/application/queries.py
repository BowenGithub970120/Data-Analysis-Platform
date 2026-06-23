"""数据中心上下文 - CQRS 查询"""

from dataclasses import dataclass


@dataclass
class ListDataSourcesQuery:
    """查询数据源列表"""

    owner_id: str
    is_admin: bool
    keyword: str | None = None
    page: int = 1
    page_size: int = 20


@dataclass
class GetDataSourceQuery:
    """获取单个数据源"""

    source_id: str


@dataclass
class ListDataTablesQuery:
    """查询数据表列表"""

    source_id: str
    keyword: str | None = None
    page: int = 1
    page_size: int = 20


@dataclass
class GetDataTableQuery:
    """获取单个数据表"""

    table_id: str


@dataclass
class ListSyncTasksQuery:
    """查询同步任务列表"""

    source_id: str | None = None
    status: str | None = None
    page: int = 1
    page_size: int = 20


@dataclass
class GetSyncTaskQuery:
    """获取单个同步任务"""

    task_id: str


@dataclass
class GetSyncTaskStatsQuery:
    """获取同步任务统计"""

    source_id: str | None = None
