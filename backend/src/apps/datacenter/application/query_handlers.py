"""数据中心上下文 - 查询处理器"""

from ..domain.repositories import (
    DataSourceRepository,
    DataSyncTaskRepository,
    DataTableRepository,
)
from .queries import (
    GetDataSourceQuery,
    GetDataTableQuery,
    GetSyncTaskQuery,
    GetSyncTaskStatsQuery,
    ListDataSourcesQuery,
    ListDataTablesQuery,
    ListSyncTasksQuery,
)


class DataSourceQueryHandler:
    """数据源查询处理器"""

    def __init__(self, source_repo: DataSourceRepository):
        self._source_repo = source_repo

    def handle_list(self, query: ListDataSourcesQuery) -> dict:
        """处理查询数据源列表"""
        sources, total = self._source_repo.list_sources(
            owner_id=query.owner_id,
            is_admin=query.is_admin,
            keyword=query.keyword,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [s.to_dict() for s in sources],
            "total": total,
            "success": True,
        }

    def handle_get(self, query: GetDataSourceQuery) -> dict:
        """处理获取单个数据源"""
        source = self._source_repo.get_source(query.source_id)
        if not source:
            return {"success": False, "error": "数据源不存在", "code": 404}
        return {"data": source.to_dict(), "success": True}

    def handle_count(self, owner_id: str) -> dict:
        """处理统计数据源数量"""
        count = self._source_repo.count_by_owner(owner_id)
        return {"data": {"count": count}, "success": True}


class DataTableQueryHandler:
    """数据表查询处理器"""

    def __init__(self, table_repo: DataTableRepository):
        self._table_repo = table_repo

    def handle_list(self, query: ListDataTablesQuery) -> dict:
        """处理查询数据表列表"""
        tables, total = self._table_repo.list_tables(
            source_id=query.source_id,
            keyword=query.keyword,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [t.to_dict() for t in tables],
            "total": total,
            "success": True,
        }

    def handle_get(self, query: GetDataTableQuery) -> dict:
        """处理获取单个数据表"""
        table = self._table_repo.get_table(query.table_id)
        if not table:
            return {"success": False, "error": "数据表不存在", "code": 404}
        return {"data": table.to_dict(), "success": True}


class SyncTaskQueryHandler:
    """同步任务查询处理器"""

    def __init__(self, task_repo: DataSyncTaskRepository):
        self._task_repo = task_repo

    def handle_list(self, query: ListSyncTasksQuery) -> dict:
        """处理查询同步任务列表"""
        tasks, total = self._task_repo.list_tasks(
            source_id=query.source_id,
            status=query.status,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [t.to_dict() for t in tasks],
            "total": total,
            "success": True,
        }

    def handle_get(self, query: GetSyncTaskQuery) -> dict:
        """处理获取单个同步任务"""
        task = self._task_repo.get_task(query.task_id)
        if not task:
            return {"success": False, "error": "同步任务不存在", "code": 404}
        return {"data": task.to_dict(), "success": True}

    def handle_get_running_tasks(self) -> dict:
        """处理获取正在运行的任务"""
        tasks = self._task_repo.get_running_tasks()
        return {
            "data": [t.to_dict() for t in tasks],
            "total": len(tasks),
            "success": True,
        }

    def handle_get_stats(self, query: GetSyncTaskStatsQuery) -> dict:
        """处理获取同步任务统计"""
        # 获取所有任务
        all_tasks, total = self._task_repo.list_tasks(
            source_id=query.source_id,
            page=1,
            page_size=10000,  # 获取所有任务用于统计
        )

        # 统计各状态数量
        status_counts = {
            "pending": 0,
            "running": 0,
            "success": 0,
            "failed": 0,
            "cancelled": 0,
        }

        for task in all_tasks:
            status = task.status.value if hasattr(task.status, "value") else task.status
            if status in status_counts:
                status_counts[status] += 1

        return {
            "data": {
                "total": total,
                "statusCounts": status_counts,
            },
            "success": True,
        }
