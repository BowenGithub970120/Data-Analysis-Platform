"""爬虫领域 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from .entities import Article, CrawlTask, DataSource


class ArticleRepository(ABC):
    """文章仓储接口"""

    @abstractmethod
    def get_by_id(self, article_id: int) -> Article | None:
        """根据ID获取文章"""
        raise NotImplementedError()

    @abstractmethod
    def get_all(
        self,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 20,
        sort_by: str = "publish_time",
        order: str = "desc",
    ) -> tuple[list[Article], int]:
        """获取文章列表"""
        raise NotImplementedError()

    @abstractmethod
    def save(self, article: Article) -> Article:
        """保存文章"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, article_id: int) -> bool:
        """删除文章"""
        raise NotImplementedError()

    @abstractmethod
    def batch_delete(self, article_ids: list[int]) -> int:
        """批量删除文章"""
        raise NotImplementedError()

    @abstractmethod
    def get_sources(self) -> list[str]:
        """获取所有来源"""
        raise NotImplementedError()

    @abstractmethod
    def get_filter_options(self) -> dict[str, Any]:
        """获取筛选选项"""
        raise NotImplementedError()

    @abstractmethod
    def get_stats(self) -> dict[str, Any]:
        """获取统计信息"""
        raise NotImplementedError()


class CrawlTaskRepository(ABC):
    """爬取任务仓储接口"""

    @abstractmethod
    def get_by_id(self, task_id: int) -> CrawlTask | None:
        """根据ID获取任务"""
        raise NotImplementedError()

    @abstractmethod
    def get_all(self, status: str | None = None) -> list[CrawlTask]:
        """获取所有任务"""
        raise NotImplementedError()

    @abstractmethod
    def save(self, task: CrawlTask) -> CrawlTask:
        """保存任务"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, task_id: int) -> bool:
        """删除任务"""
        raise NotImplementedError()


class DataSourceRepository(ABC):
    """数据源仓储接口"""

    @abstractmethod
    def get_by_id(self, source_id: int) -> DataSource | None:
        """根据ID获取数据源"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_name(self, name: str) -> DataSource | None:
        """根据名称获取数据源"""
        raise NotImplementedError()

    @abstractmethod
    def get_all(self, enabled_only: bool = False) -> list[DataSource]:
        """获取所有数据源"""
        raise NotImplementedError()

    @abstractmethod
    def save(self, source: DataSource) -> DataSource:
        """保存数据源"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, source_id: int) -> bool:
        """删除数据源"""
        raise NotImplementedError()
