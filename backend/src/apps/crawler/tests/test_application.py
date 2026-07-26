"""crawler 应用层单元测试。

测试 application/command_handlers.py 和 application/query_handlers.py。
使用 MagicMock mock 仓储接口，不依赖真实数据库。
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock

import pytest

from backend.src.apps.crawler.application.command_handlers import (
    ArticleCommandHandler,
    CrawlTaskCommandHandler,
    DataSourceCommandHandler,
)
from backend.src.apps.crawler.application.commands import (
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
from backend.src.apps.crawler.application.query_handlers import (
    ArticleQueryHandler,
    CrawlTaskQueryHandler,
    DataSourceQueryHandler,
)
from backend.src.apps.crawler.application.queries import (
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
from backend.src.apps.crawler.domain.entities import Article, CrawlTask, DataSource

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ArticleCommandHandler
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestArticleCommandHandler:
    """ArticleCommandHandler 测试。"""

    def test_handle_create_success(self) -> None:
        """创建文章成功。"""
        mock_repo = MagicMock()
        saved_article = Article(id=1, title="测试标题", content="内容", source="来源")
        mock_repo.save.return_value = saved_article

        handler = ArticleCommandHandler(mock_repo)
        command = CreateArticleCommand(
            title="测试标题",
            content="内容",
            source="来源",
            url="https://example.com",
        )
        result = handler.handle_create(command)

        assert result["success"] is True
        assert result["data"]["id"] == 1
        assert result["data"]["title"] == "测试标题"
        mock_repo.save.assert_called_once()

    def test_handle_create_with_metadata(self) -> None:
        """创建文章带 metadata。"""
        mock_repo = MagicMock()
        mock_repo.save.return_value = Article(id=1, title="T")

        handler = ArticleCommandHandler(mock_repo)
        command = CreateArticleCommand(
            title="T",
            content="C",
            source="S",
            url="U",
            metadata={"key": "value"},
        )
        result = handler.handle_create(command)

        assert result["success"] is True
        # 验证保存的 article 携带了 metadata
        saved_arg = mock_repo.save.call_args[0][0]
        assert saved_arg.metadata == {"key": "value"}

    def test_handle_update_success(self) -> None:
        """更新文章成功。"""
        existing = Article(id=1, title="旧标题", content="旧内容", source="旧来源")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = ArticleCommandHandler(mock_repo)
        command = UpdateArticleCommand(article_id=1, title="新标题")
        result = handler.handle_update(command)

        assert result["success"] is True
        assert existing.title == "新标题"
        mock_repo.get_by_id.assert_called_once_with(1)
        mock_repo.save.assert_called_once()

    def test_handle_update_not_found(self) -> None:
        """更新不存在的文章返回失败。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = ArticleCommandHandler(mock_repo)
        command = UpdateArticleCommand(article_id=999, title="新标题")
        result = handler.handle_update(command)

        assert result["success"] is False
        assert result["code"] == 400
        assert "不存在" in result["error"]
        mock_repo.save.assert_not_called()

    def test_handle_update_partial_fields(self) -> None:
        """部分字段更新。"""
        existing = Article(id=1, title="标题", content="内容", source="来源")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = ArticleCommandHandler(mock_repo)
        command = UpdateArticleCommand(article_id=1, content="新内容")
        handler.handle_update(command)

        assert existing.title == "标题"  # 未修改
        assert existing.content == "新内容"  # 已修改

    def test_handle_delete_success(self) -> None:
        """删除文章成功。"""
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True

        handler = ArticleCommandHandler(mock_repo)
        command = DeleteArticleCommand(article_id=1)
        result = handler.handle_delete(command)

        assert result["success"] is True
        mock_repo.delete.assert_called_once_with(1)

    def test_handle_delete_not_found(self) -> None:
        """删除不存在的文章返回失败。"""
        mock_repo = MagicMock()
        mock_repo.delete.return_value = False

        handler = ArticleCommandHandler(mock_repo)
        command = DeleteArticleCommand(article_id=999)
        result = handler.handle_delete(command)

        assert result["success"] is False

    def test_handle_batch_delete(self) -> None:
        """批量删除文章。"""
        mock_repo = MagicMock()
        mock_repo.batch_delete.return_value = 3

        handler = ArticleCommandHandler(mock_repo)
        command = BatchDeleteArticlesCommand(article_ids=[1, 2, 3])
        result = handler.handle_batch_delete(command)

        assert result["success"] is True
        assert result["deleted"] == 3
        mock_repo.batch_delete.assert_called_once_with([1, 2, 3])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlTaskCommandHandler
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlTaskCommandHandler:
    """CrawlTaskCommandHandler 测试。"""

    def test_handle_create_success(self) -> None:
        """创建任务成功。"""
        mock_repo = MagicMock()
        saved_task = CrawlTask(id=1, name="任务", source="来源", status="pending")
        mock_repo.save.return_value = saved_task

        handler = CrawlTaskCommandHandler(mock_repo)
        command = CreateCrawlTaskCommand(name="任务", source="来源")
        result = handler.handle_create(command)

        assert result["success"] is True
        assert result["data"]["id"] == 1
        mock_repo.save.assert_called_once()

    def test_handle_create_invalid(self) -> None:
        """创建无效任务返回失败。"""
        mock_repo = MagicMock()

        handler = CrawlTaskCommandHandler(mock_repo)
        command = CreateCrawlTaskCommand(name="", source="来源")
        result = handler.handle_create(command)

        assert result["success"] is False
        assert result["code"] == 400
        mock_repo.save.assert_not_called()

    def test_handle_update_status_success(self) -> None:
        """更新任务状态成功。"""
        existing = CrawlTask(id=1, name="任务", source="来源", status="pending")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = CrawlTaskCommandHandler(mock_repo)
        command = UpdateCrawlTaskStatusCommand(task_id=1, status="running")
        result = handler.handle_update_status(command)

        assert result["success"] is True
        assert existing.status == "running"
        mock_repo.save.assert_called_once()

    def test_handle_update_status_with_error(self) -> None:
        """更新任务状态带错误信息。"""
        existing = CrawlTask(id=1, name="任务", source="来源", status="running")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = CrawlTaskCommandHandler(mock_repo)
        command = UpdateCrawlTaskStatusCommand(task_id=1, status="failed", error="超时")
        handler.handle_update_status(command)

        assert existing.status == "failed"
        assert existing.config["error"] == "超时"

    def test_handle_update_status_not_found(self) -> None:
        """更新不存在的任务返回失败。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = CrawlTaskCommandHandler(mock_repo)
        command = UpdateCrawlTaskStatusCommand(task_id=999, status="running")
        result = handler.handle_update_status(command)

        assert result["success"] is False
        assert "不存在" in result["error"]

    def test_handle_delete_success(self) -> None:
        """删除任务成功。"""
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True

        handler = CrawlTaskCommandHandler(mock_repo)
        command = DeleteCrawlTaskCommand(task_id=1)
        result = handler.handle_delete(command)

        assert result["success"] is True
        mock_repo.delete.assert_called_once_with(1)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSourceCommandHandler
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSourceCommandHandler:
    """DataSourceCommandHandler 测试。"""

    def test_handle_create_success(self) -> None:
        """创建数据源成功。"""
        mock_repo = MagicMock()
        saved = DataSource(id=1, name="数据源", url="https://example.com", source_type="web")
        mock_repo.save.return_value = saved

        handler = DataSourceCommandHandler(mock_repo)
        command = CreateDataSourceCommand(name="数据源", url="https://example.com")
        result = handler.handle_create(command)

        assert result["success"] is True
        assert result["data"]["id"] == 1

    def test_handle_create_invalid(self) -> None:
        """创建无效数据源返回失败。"""
        mock_repo = MagicMock()

        handler = DataSourceCommandHandler(mock_repo)
        command = CreateDataSourceCommand(name="", url="https://example.com")
        result = handler.handle_create(command)

        assert result["success"] is False
        mock_repo.save.assert_not_called()

    def test_handle_update_success(self) -> None:
        """更新数据源成功。"""
        existing = DataSource(id=1, name="旧名", url="https://old.com", source_type="web")
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = DataSourceCommandHandler(mock_repo)
        command = UpdateDataSourceCommand(source_id=1, name="新名")
        result = handler.handle_update(command)

        assert result["success"] is True
        assert existing.name == "新名"

    def test_handle_update_enable(self) -> None:
        """更新数据源启用状态。"""
        existing = DataSource(id=1, name="数据源", url="https://example.com", enabled=False)
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = DataSourceCommandHandler(mock_repo)
        command = UpdateDataSourceCommand(source_id=1, enabled=True)
        handler.handle_update(command)

        assert existing.enabled is True

    def test_handle_update_not_found(self) -> None:
        """更新不存在的数据源返回失败。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = DataSourceCommandHandler(mock_repo)
        command = UpdateDataSourceCommand(source_id=999, name="新名")
        result = handler.handle_update(command)

        assert result["success"] is False

    def test_handle_delete(self) -> None:
        """删除数据源。"""
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True

        handler = DataSourceCommandHandler(mock_repo)
        command = DeleteDataSourceCommand(source_id=1)
        result = handler.handle_delete(command)

        assert result["success"] is True

    def test_handle_enable(self) -> None:
        """启用数据源。"""
        existing = DataSource(id=1, name="数据源", url="https://example.com", enabled=False)
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = DataSourceCommandHandler(mock_repo)
        command = EnableDataSourceCommand(source_id=1)
        result = handler.handle_enable(command)

        assert result["success"] is True
        assert existing.enabled is True

    def test_handle_enable_not_found(self) -> None:
        """启用不存在的数据源返回失败。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = DataSourceCommandHandler(mock_repo)
        command = EnableDataSourceCommand(source_id=999)
        result = handler.handle_enable(command)

        assert result["success"] is False

    def test_handle_disable(self) -> None:
        """禁用数据源。"""
        existing = DataSource(id=1, name="数据源", url="https://example.com", enabled=True)
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing

        handler = DataSourceCommandHandler(mock_repo)
        command = DisableDataSourceCommand(source_id=1)
        result = handler.handle_disable(command)

        assert result["success"] is True
        assert existing.enabled is False

    def test_handle_disable_not_found(self) -> None:
        """禁用不存在的数据源返回失败。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = DataSourceCommandHandler(mock_repo)
        command = DisableDataSourceCommand(source_id=999)
        result = handler.handle_disable(command)

        assert result["success"] is False


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ArticleQueryHandler
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestArticleQueryHandler:
    """ArticleQueryHandler 测试。"""

    def test_handle_get_articles(self) -> None:
        """获取文章列表。"""
        mock_repo = MagicMock()
        articles = [
            Article(id=1, title="文章A"),
            Article(id=2, title="文章B"),
        ]
        mock_repo.get_all.return_value = (articles, 2)

        handler = ArticleQueryHandler(mock_repo)
        query = GetArticlesQuery(page=1, page_size=20)
        result = handler.handle_get_articles(query)

        assert len(result["data"]) == 2
        assert result["total"] == 2
        assert result["page"] == 1
        assert result["pageSize"] == 20
        mock_repo.get_all.assert_called_once()

    def test_handle_get_articles_with_filters(self) -> None:
        """带过滤条件获取文章列表。"""
        mock_repo = MagicMock()
        mock_repo.get_all.return_value = ([], 0)

        handler = ArticleQueryHandler(mock_repo)
        query = GetArticlesQuery(
            keyword="牛肉",
            source="必孚",
            category="市场",
            date_from="2026-01-01",
            date_to="2026-12-31",
        )
        result = handler.handle_get_articles(query)

        assert result["total"] == 0
        call_kwargs = mock_repo.get_all.call_args
        assert call_kwargs.kwargs["filters"]["keyword"] == "牛肉"
        assert call_kwargs.kwargs["filters"]["source"] == "必孚"

    def test_handle_get_by_id_found(self) -> None:
        """根据ID获取文章（存在）。"""
        mock_repo = MagicMock()
        article = Article(id=1, title="测试")
        mock_repo.get_by_id.return_value = article

        handler = ArticleQueryHandler(mock_repo)
        query = GetArticleByIdQuery(article_id=1)
        result = handler.handle_get_by_id(query)

        assert result["success"] is True
        assert result["data"]["id"] == 1

    def test_handle_get_by_id_not_found(self) -> None:
        """根据ID获取文章（不存在）。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = ArticleQueryHandler(mock_repo)
        query = GetArticleByIdQuery(article_id=999)
        result = handler.handle_get_by_id(query)

        assert result["success"] is False
        assert "不存在" in result["error"]

    def test_handle_get_sources(self) -> None:
        """获取所有来源。"""
        mock_repo = MagicMock()
        mock_repo.get_sources.return_value = ["必孚", "牧集"]

        handler = ArticleQueryHandler(mock_repo)
        query = GetSourcesQuery()
        result = handler.handle_get_sources(query)

        assert result["success"] is True
        assert result["data"] == ["必孚", "牧集"]

    def test_handle_get_filter_options(self) -> None:
        """获取筛选选项。"""
        mock_repo = MagicMock()
        mock_repo.get_filter_options.return_value = {"categories": ["市场", "新闻"]}

        handler = ArticleQueryHandler(mock_repo)
        query = GetFilterOptionsQuery()
        result = handler.handle_get_filter_options(query)

        assert result["success"] is True
        assert "categories" in result["data"]

    def test_handle_get_stats(self) -> None:
        """获取统计信息。"""
        mock_repo = MagicMock()
        mock_repo.get_stats.return_value = {"total": 100, "today": 5}

        handler = ArticleQueryHandler(mock_repo)
        query = GetStatsQuery()
        result = handler.handle_get_stats(query)

        assert result["success"] is True
        assert result["data"]["total"] == 100


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlTaskQueryHandler
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlTaskQueryHandler:
    """CrawlTaskQueryHandler 测试。"""

    def test_handle_get_tasks(self) -> None:
        """获取任务列表。"""
        mock_repo = MagicMock()
        tasks = [CrawlTask(id=1, name="任务A"), CrawlTask(id=2, name="任务B")]
        mock_repo.get_all.return_value = tasks

        handler = CrawlTaskQueryHandler(mock_repo)
        query = GetCrawlTasksQuery()
        result = handler.handle_get_tasks(query)

        assert result["success"] is True
        assert len(result["data"]) == 2
        mock_repo.get_all.assert_called_once_with(status=None)

    def test_handle_get_tasks_with_status(self) -> None:
        """按状态获取任务列表。"""
        mock_repo = MagicMock()
        mock_repo.get_all.return_value = []

        handler = CrawlTaskQueryHandler(mock_repo)
        query = GetCrawlTasksQuery(status="running")
        handler.handle_get_tasks(query)

        mock_repo.get_all.assert_called_once_with(status="running")

    def test_handle_get_by_id_found(self) -> None:
        """根据ID获取任务（存在）。"""
        mock_repo = MagicMock()
        task = CrawlTask(id=1, name="任务")
        mock_repo.get_by_id.return_value = task

        handler = CrawlTaskQueryHandler(mock_repo)
        query = GetCrawlTaskByIdQuery(task_id=1)
        result = handler.handle_get_by_id(query)

        assert result["success"] is True
        assert result["data"]["id"] == 1

    def test_handle_get_by_id_not_found(self) -> None:
        """根据ID获取任务（不存在）。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = CrawlTaskQueryHandler(mock_repo)
        query = GetCrawlTaskByIdQuery(task_id=999)
        result = handler.handle_get_by_id(query)

        assert result["success"] is False
        assert "不存在" in result["error"]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSourceQueryHandler
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSourceQueryHandler:
    """DataSourceQueryHandler 测试。"""

    def test_handle_get_sources(self) -> None:
        """获取数据源列表。"""
        mock_repo = MagicMock()
        sources = [DataSource(id=1, name="数据源A"), DataSource(id=2, name="数据源B")]
        mock_repo.get_all.return_value = sources

        handler = DataSourceQueryHandler(mock_repo)
        query = GetDataSourcesQuery()
        result = handler.handle_get_sources(query)

        assert result["success"] is True
        assert len(result["data"]) == 2
        mock_repo.get_all.assert_called_once_with(enabled_only=False)

    def test_handle_get_sources_enabled_only(self) -> None:
        """仅获取已启用的数据源。"""
        mock_repo = MagicMock()
        mock_repo.get_all.return_value = []

        handler = DataSourceQueryHandler(mock_repo)
        query = GetDataSourcesQuery(enabled_only=True)
        handler.handle_get_sources(query)

        mock_repo.get_all.assert_called_once_with(enabled_only=True)

    def test_handle_get_by_id_found(self) -> None:
        """根据ID获取数据源（存在）。"""
        mock_repo = MagicMock()
        source = DataSource(id=1, name="数据源")
        mock_repo.get_by_id.return_value = source

        handler = DataSourceQueryHandler(mock_repo)
        query = GetDataSourceByIdQuery(source_id=1)
        result = handler.handle_get_by_id(query)

        assert result["success"] is True
        assert result["data"]["id"] == 1

    def test_handle_get_by_id_not_found(self) -> None:
        """根据ID获取数据源（不存在）。"""
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None

        handler = DataSourceQueryHandler(mock_repo)
        query = GetDataSourceByIdQuery(source_id=999)
        result = handler.handle_get_by_id(query)

        assert result["success"] is False
        assert "不存在" in result["error"]
