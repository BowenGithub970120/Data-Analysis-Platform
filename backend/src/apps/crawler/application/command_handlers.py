"""爬虫领域 - 命令处理器"""

from typing import Any

from ..domain.entities import Article, CrawlTask, DataSource
from ..domain.repositories import ArticleRepository, CrawlTaskRepository, DataSourceRepository
from ..domain.services import CrawlTaskService, DataSourceService
from .commands import (
    BatchDeleteArticlesCommand,
    CreateArticleCommand,
    CreateCrawlTaskCommand,
    CreateDataSourceCommand,
    DeleteArticleCommand,
    DeleteCrawlTaskCommand,
    DeleteDataSourceCommand,
    DisableDataSourceCommand,
    EnableDataSourceCommand,
    UpdateArticleCommand,
    UpdateCrawlTaskStatusCommand,
    UpdateDataSourceCommand,
)


class ArticleCommandHandler:
    """文章命令处理器"""

    def __init__(self, article_repo: ArticleRepository):
        self._article_repo = article_repo

    def handle_create(self, command: CreateArticleCommand) -> dict[str, Any]:
        """处理创建文章命令"""
        article = Article(
            title=command.title,
            content=command.content,
            source=command.source,
            url=command.url,
            category=command.category,
            product_type=command.product_type,
            metadata=command.metadata or {},
        )

        saved_article = self._article_repo.save(article)
        return {
            "success": True,
            "data": saved_article.to_dict(),
        }

    def handle_update(self, command: UpdateArticleCommand) -> dict[str, Any]:
        """处理更新文章命令"""
        article = self._article_repo.get_by_id(command.article_id)
        if not article:
            return {"success": False, "code": 400, "error": "文章不存在"}

        if command.title is not None:
            article.title = command.title
        if command.content is not None:
            article.content = command.content
        if command.source is not None:
            article.source = command.source
        if command.url is not None:
            article.url = command.url
        if command.category is not None:
            article.category = command.category
        if command.product_type is not None:
            article.product_type = command.product_type
        if command.metadata is not None:
            article.metadata = command.metadata

        saved_article = self._article_repo.save(article)
        return {
            "success": True,
            "data": saved_article.to_dict(),
        }

    def handle_delete(self, command: DeleteArticleCommand) -> dict[str, Any]:
        """处理删除文章命令"""
        deleted = self._article_repo.delete(command.article_id)
        return {"success": deleted}

    def handle_batch_delete(self, command: BatchDeleteArticlesCommand) -> dict[str, Any]:
        """处理批量删除文章命令"""
        count = self._article_repo.batch_delete(command.article_ids)
        return {"success": True, "deleted": count}


class CrawlTaskCommandHandler:
    """爬取任务命令处理器"""

    def __init__(self, task_repo: CrawlTaskRepository):
        self._task_repo = task_repo

    def handle_create(self, command: CreateCrawlTaskCommand) -> dict[str, Any]:
        """处理创建任务命令"""
        task = CrawlTask(
            name=command.name,
            source=command.source,
            config=command.config or {},
        )

        valid, error = CrawlTaskService.validate_task(task)
        if not valid:
            return {"success": False, "code": 400, "error": error}

        saved_task = self._task_repo.save(task)
        return {
            "success": True,
            "data": saved_task.to_dict(),
        }

    def handle_update_status(self, command: UpdateCrawlTaskStatusCommand) -> dict[str, Any]:
        """处理更新任务状态命令"""
        task = self._task_repo.get_by_id(command.task_id)
        if not task:
            return {"success": False, "code": 400, "error": "任务不存在"}

        task.status = command.status
        if command.error:
            task.config["error"] = command.error
        task.updated_at = __import__("datetime").datetime.now()

        saved_task = self._task_repo.save(task)
        return {
            "success": True,
            "data": saved_task.to_dict(),
        }

    def handle_delete(self, command: DeleteCrawlTaskCommand) -> dict[str, Any]:
        """处理删除任务命令"""
        deleted = self._task_repo.delete(command.task_id)
        return {"success": deleted}


class DataSourceCommandHandler:
    """数据源命令处理器"""

    def __init__(self, source_repo: DataSourceRepository):
        self._source_repo = source_repo

    def handle_create(self, command: CreateDataSourceCommand) -> dict[str, Any]:
        """处理创建数据源命令"""
        source = DataSource(
            name=command.name,
            url=command.url,
            source_type=command.source_type,
            enabled=command.enabled,
        )

        valid, error = DataSourceService.validate_source(source)
        if not valid:
            return {"success": False, "code": 400, "error": error}

        saved_source = self._source_repo.save(source)
        return {
            "success": True,
            "data": saved_source.to_dict(),
        }

    def handle_update(self, command: UpdateDataSourceCommand) -> dict[str, Any]:
        """处理更新数据源命令"""
        source = self._source_repo.get_by_id(command.source_id)
        if not source:
            return {"success": False, "code": 400, "error": "数据源不存在"}

        if command.name is not None:
            source.name = command.name
        if command.url is not None:
            source.url = command.url
        if command.source_type is not None:
            source.source_type = command.source_type
        if command.enabled is not None:
            if command.enabled:
                source.enable()
            else:
                source.disable()

        saved_source = self._source_repo.save(source)
        return {
            "success": True,
            "data": saved_source.to_dict(),
        }

    def handle_delete(self, command: DeleteDataSourceCommand) -> dict[str, Any]:
        """处理删除数据源命令"""
        deleted = self._source_repo.delete(command.source_id)
        return {"success": deleted}

    def handle_enable(self, command: EnableDataSourceCommand) -> dict[str, Any]:
        """处理启用数据源命令"""
        source = self._source_repo.get_by_id(command.source_id)
        if not source:
            return {"success": False, "code": 400, "error": "数据源不存在"}

        source.enable()
        saved_source = self._source_repo.save(source)
        return {
            "success": True,
            "data": saved_source.to_dict(),
        }

    def handle_disable(self, command: DisableDataSourceCommand) -> dict[str, Any]:
        """处理禁用数据源命令"""
        source = self._source_repo.get_by_id(command.source_id)
        if not source:
            return {"success": False, "code": 400, "error": "数据源不存在"}

        source.disable()
        saved_source = self._source_repo.save(source)
        return {
            "success": True,
            "data": saved_source.to_dict(),
        }
