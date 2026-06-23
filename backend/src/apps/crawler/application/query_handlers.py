"""爬虫领域 - 查询处理器"""

from typing import Any

from ..domain.repositories import ArticleRepository, CrawlTaskRepository, DataSourceRepository
from .queries import (
    GetArticleByIdQuery,
    GetArticlesQuery,
    GetCrawlTaskByIdQuery,
    GetCrawlTasksQuery,
    GetDataSourceByIdQuery,
    GetDataSourcesQuery,
    GetFilterOptionsQuery,
    GetSourcesQuery,
    GetStatsQuery,
)


class ArticleQueryHandler:
    """文章查询处理器"""

    def __init__(self, article_repo: ArticleRepository):
        self._article_repo = article_repo

    def handle_get_articles(self, query: GetArticlesQuery) -> dict[str, Any]:
        """处理获取文章列表查询"""
        filters = {}
        if query.keyword:
            filters["keyword"] = query.keyword
        if query.source:
            filters["source"] = query.source
        if query.category:
            filters["category"] = query.category
        if query.product_type:
            filters["product_type"] = query.product_type
        if query.date_from:
            filters["date_from"] = query.date_from
        if query.date_to:
            filters["date_to"] = query.date_to

        articles, total = self._article_repo.get_all(
            filters=filters if filters else None,
            page=query.page,
            page_size=query.page_size,
            sort_by=query.sort_by,
            order=query.order,
        )

        return {
            "data": [article.to_dict() for article in articles],
            "total": total,
            "page": query.page,
            "pageSize": query.page_size,
        }

    def handle_get_by_id(self, query: GetArticleByIdQuery) -> dict[str, Any]:
        """处理根据ID获取文章查询"""
        article = self._article_repo.get_by_id(query.article_id)
        if not article:
            return {"success": False, "code": 400, "error": "文章不存在"}

        return {
            "success": True,
            "data": article.to_dict(),
        }

    def handle_get_sources(self, query: GetSourcesQuery) -> dict[str, Any]:
        """处理获取所有来源查询"""
        sources = self._article_repo.get_sources()
        return {
            "success": True,
            "data": sources,
        }

    def handle_get_filter_options(self, query: GetFilterOptionsQuery) -> dict[str, Any]:
        """处理获取筛选选项查询"""
        options = self._article_repo.get_filter_options()
        return {
            "success": True,
            "data": options,
        }

    def handle_get_stats(self, query: GetStatsQuery) -> dict[str, Any]:
        """处理获取统计信息查询"""
        stats = self._article_repo.get_stats()
        return {
            "success": True,
            "data": stats,
        }


class CrawlTaskQueryHandler:
    """爬取任务查询处理器"""

    def __init__(self, task_repo: CrawlTaskRepository):
        self._task_repo = task_repo

    def handle_get_tasks(self, query: GetCrawlTasksQuery) -> dict[str, Any]:
        """处理获取任务列表查询"""
        tasks = self._task_repo.get_all(status=query.status)
        return {
            "success": True,
            "data": [task.to_dict() for task in tasks],
        }

    def handle_get_by_id(self, query: GetCrawlTaskByIdQuery) -> dict[str, Any]:
        """处理根据ID获取任务查询"""
        task = self._task_repo.get_by_id(query.task_id)
        if not task:
            return {"success": False, "code": 400, "error": "任务不存在"}

        return {
            "success": True,
            "data": task.to_dict(),
        }


class DataSourceQueryHandler:
    """数据源查询处理器"""

    def __init__(self, source_repo: DataSourceRepository):
        self._source_repo = source_repo

    def handle_get_sources(self, query: GetDataSourcesQuery) -> dict[str, Any]:
        """处理获取数据源列表查询"""
        sources = self._source_repo.get_all(enabled_only=query.enabled_only)
        return {
            "success": True,
            "data": [source.to_dict() for source in sources],
        }

    def handle_get_by_id(self, query: GetDataSourceByIdQuery) -> dict[str, Any]:
        """处理根据ID获取数据源查询"""
        source = self._source_repo.get_by_id(query.source_id)
        if not source:
            return {"success": False, "code": 400, "error": "数据源不存在"}

        return {
            "success": True,
            "data": source.to_dict(),
        }
