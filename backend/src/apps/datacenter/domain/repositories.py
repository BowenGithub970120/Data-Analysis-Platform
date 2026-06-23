"""数据中心上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from .entities import DataSource, DataSyncTask, DataTable


class DataSourceRepository(ABC):
    """数据源仓储接口"""

    @abstractmethod
    def list_sources(
        self,
        owner_id: str,
        is_admin: bool,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DataSource], int]:
        """获取数据源列表"""
        ...

    @abstractmethod
    def get_source(self, source_id: str) -> DataSource | None:
        """获取单个数据源"""
        ...

    @abstractmethod
    def get_source_by_name(self, name: str, owner_id: str) -> DataSource | None:
        """根据名称获取数据源"""
        ...

    @abstractmethod
    def create_source(self, source: DataSource) -> str:
        """创建数据源"""
        ...

    @abstractmethod
    def update_source(self, source_id: str, data: dict[str, Any]) -> None:
        """更新数据源"""
        ...

    @abstractmethod
    def delete_source(self, source_id: str) -> None:
        """删除数据源"""
        ...

    @abstractmethod
    def count_by_owner(self, owner_id: str) -> int:
        """统计用户的数据源数量"""
        ...


class DataTableRepository(ABC):
    """数据表仓储接口"""

    @abstractmethod
    def list_tables(
        self,
        source_id: str,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DataTable], int]:
        """获取数据表列表"""
        ...

    @abstractmethod
    def get_table(self, table_id: str) -> DataTable | None:
        """获取单个数据表"""
        ...

    @abstractmethod
    def get_table_by_name(self, source_id: str, table_name: str) -> DataTable | None:
        """根据表名获取数据表"""
        ...

    @abstractmethod
    def create_table(self, table: DataTable) -> str:
        """创建数据表记录"""
        ...

    @abstractmethod
    def update_table(self, table_id: str, data: dict[str, Any]) -> None:
        """更新数据表"""
        ...

    @abstractmethod
    def delete_table(self, table_id: str) -> None:
        """删除数据表记录"""
        ...

    @abstractmethod
    def delete_by_source(self, source_id: str) -> None:
        """删除数据源的所有表记录"""
        ...


class DataSyncTaskRepository(ABC):
    """数据同步任务仓储接口"""

    @abstractmethod
    def list_tasks(
        self,
        source_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DataSyncTask], int]:
        """获取同步任务列表"""
        ...

    @abstractmethod
    def get_task(self, task_id: str) -> DataSyncTask | None:
        """获取单个同步任务"""
        ...

    @abstractmethod
    def create_task(self, task: DataSyncTask) -> str:
        """创建同步任务"""
        ...

    @abstractmethod
    def update_task(self, task_id: str, data: dict[str, Any]) -> None:
        """更新同步任务"""
        ...

    @abstractmethod
    def delete_task(self, task_id: str) -> None:
        """删除同步任务"""
        ...

    @abstractmethod
    def get_running_tasks(self) -> list[DataSyncTask]:
        """获取正在运行的任务"""
        ...

    @abstractmethod
    def count_by_source(self, source_id: str) -> int:
        """统计数据源的同步任务数量"""
        ...
