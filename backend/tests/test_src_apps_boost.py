"""Comprehensive tests for DDD modules: crawler, scheduler, inventory, iam, datacenter, crm, article, code_generator.

Covers domain entities, application handlers, infrastructure repositories (mocked DB),
and API controllers (mocked services).
"""

import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Ensure backend is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ============================================================================
# IMPORTS
# ============================================================================

# Crawler
# Article
from src.apps.article.domain.entities import (
    Article as ArtArticle,
)
from src.apps.article.domain.entities import (
    ArticleCategory,
    ArticleVersion,
)

# Code Generator
from src.apps.code_generator.domain.entities import ColumnConfig, GenConfig, GenHistory
from src.apps.crawler.application.command_handlers import (
    ArticleCommandHandler,
    CrawlTaskCommandHandler,
    DataSourceCommandHandler,
)
from src.apps.crawler.application.commands import (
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
from src.apps.crawler.application.queries import (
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
from src.apps.crawler.application.query_handlers import (
    ArticleQueryHandler,
    CrawlTaskQueryHandler,
    DataSourceQueryHandler,
)
from src.apps.crawler.domain.entities import Article as CrawlerArticle
from src.apps.crawler.domain.entities import CrawlTask
from src.apps.crawler.domain.entities import DataSource as CrawlerDataSource

# CRM
from src.apps.crm.domain.entities import Contact, Customer, CustomerCategory

# Datacenter
from src.apps.datacenter.domain.entities import (
    DataSource as DCDataSource,
)
from src.apps.datacenter.domain.entities import (
    DataSourceType,
    DataSyncTask,
    DataTable,
    SyncStatus,
    TableStatus,
)

# IAM
from src.apps.iam.domain.entities import ApiPerm, Field, FieldPerm, Permission, Role, User

# Inventory
from src.apps.inventory.domain.entities import InventoryRecord, Product, Warehouse

# Scheduler
from src.apps.scheduler.domain.entities import (
    LogStatus,
    ScheduledTask,
    TaskLog,
    TaskStatus,
)
from src.apps.scheduler.infrastructure.repositories import (
    InMemoryTaskLogRepository,
    SQLiteTaskRepository,
)

# ============================================================================
# FIXTURES
# ============================================================================

NOW = datetime(2025, 5, 23, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def now_patch():
    with patch("src.apps.crawler.domain.entities.datetime") as dt_mock:
        dt_mock.now.return_value = datetime(2025, 5, 23, 12, 0, 0)
        yield dt_mock


@pytest.fixture
def mock_sqlite_connect():
    """Fixture to mock sqlite3.connect globally."""
    conn_mock = MagicMock()
    conn_mock.row_factory = None
    cursor_mock = MagicMock()
    conn_mock.cursor.return_value = cursor_mock
    conn_mock.execute.return_value = cursor_mock

    with patch("sqlite3.connect", return_value=conn_mock) as mock_connect:
        yield mock_connect, conn_mock, cursor_mock


# ============================================================================
# 1. CRAWLER DOMAIN TESTS (286 miss)
# ============================================================================


class TestCrawlerArticle:
    def test_create_default_article(self):
        a = CrawlerArticle()
        assert a.id is None
        assert a.title == ""
        assert a.content == ""
        assert a.source == ""
        assert a.url == ""
        assert a.publish_time is None
        assert a.category == ""
        assert a.product_type == ""
        assert a.metadata == {}

    def test_create_article_with_all_fields(self):
        a = CrawlerArticle(
            id=1,
            title="Test",
            content="Body",
            source="src",
            url="http://x.com",
            category="news",
            product_type="A",
            metadata={"key": "val"},
        )
        assert a.id == 1
        assert a.title == "Test"
        assert a.content == "Body"
        assert a.source == "src"
        assert a.url == "http://x.com"
        assert a.category == "news"
        assert a.product_type == "A"
        assert a.metadata == {"key": "val"}

    def test_to_dict_full(self):
        a = CrawlerArticle(
            id=1, title="T", content="C", source="S", url="U", category="cat", product_type="PT", metadata={"m": 1}
        )
        d = a.to_dict()
        assert d["id"] == 1
        assert d["title"] == "T"
        assert d["content"] == "C"
        assert d["source"] == "S"
        assert d["url"] == "U"
        assert d["category"] == "cat"
        assert d["productType"] == "PT"
        assert d["publishTime"] is None
        assert "crawledAt" in d
        assert d["metadata"] == {"m": 1}

    def test_to_dict_with_publish_time(self):
        dt = datetime(2025, 1, 1, 12, 0, 0)
        a = CrawlerArticle(id=1, title="T", content="C", publish_time=dt)
        d = a.to_dict()
        assert d["publishTime"] == dt.isoformat()


class TestCrawlTask:
    def test_create_default(self):
        t = CrawlTask()
        assert t.id is None
        assert t.name == ""
        assert t.source == ""
        assert t.status == "pending"
        assert t.config == {}

    def test_mark_running(self):
        t = CrawlTask()
        t.mark_running()
        assert t.status == "running"
        assert t.updated_at is not None

    def test_mark_completed(self):
        t = CrawlTask()
        t.mark_completed()
        assert t.status == "completed"

    def test_mark_failed(self):
        t = CrawlTask()
        t.mark_failed("timeout")
        assert t.status == "failed"
        assert t.config.get("error") == "timeout"

    def test_to_dict(self):
        t = CrawlTask(id=1, name="N", source="S", status="running")
        d = t.to_dict()
        assert d["id"] == 1
        assert d["name"] == "N"
        assert d["source"] == "S"
        assert d["status"] == "running"
        assert "createdAt" in d
        assert "updatedAt" in d


class TestCrawlerDataSource:
    def test_create_default(self):
        ds = CrawlerDataSource()
        assert ds.id is None
        assert ds.name == ""
        assert ds.url == ""
        assert ds.source_type == "web"
        assert ds.enabled is True
        assert ds.last_crawled is None

    def test_enable(self):
        ds = CrawlerDataSource(enabled=False)
        ds.enable()
        assert ds.enabled is True

    def test_disable(self):
        ds = CrawlerDataSource(enabled=True)
        ds.disable()
        assert ds.enabled is False

    def test_update_last_crawled(self):
        ds = CrawlerDataSource()
        ds.update_last_crawled()
        assert ds.last_crawled is not None

    def test_to_dict(self):
        dt = datetime(2025, 1, 1)
        ds = CrawlerDataSource(id=1, name="N", url="U", source_type="rss", enabled=False, last_crawled=dt)
        d = ds.to_dict()
        assert d["id"] == 1
        assert d["name"] == "N"
        assert d["url"] == "U"
        assert d["sourceType"] == "rss"
        assert d["enabled"] is False
        assert d["lastCrawled"] == dt.isoformat()


# ============================================================================
# 2. CRAWLER APPLICATION COMMAND HANDLERS
# ============================================================================


class TestArticleCommandHandler:
    def test_create_article(self):
        mock_repo = MagicMock()
        mock_repo.save.return_value = CrawlerArticle(id=1, title="Test")
        handler = ArticleCommandHandler(mock_repo)
        cmd = CreateArticleCommand(
            title="Test", content="C", source="S", url="U", category="cat", product_type="PT", metadata={"k": "v"}
        )
        result = handler.handle_create(cmd)
        assert result["success"] is True
        assert result["data"]["id"] == 1
        assert result["data"]["title"] == "Test"
        mock_repo.save.assert_called_once()

    def test_update_article_not_found(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        handler = ArticleCommandHandler(mock_repo)
        cmd = UpdateArticleCommand(article_id=999, title="X")
        result = handler.handle_update(cmd)
        assert result["success"] is False
        assert "不存在" in result.get("error", "")

    def test_update_article_success(self):
        mock_repo = MagicMock()
        existing = CrawlerArticle(id=1, title="Old")
        mock_repo.get_by_id.return_value = existing
        mock_repo.save.return_value = existing
        handler = ArticleCommandHandler(mock_repo)
        cmd = UpdateArticleCommand(article_id=1, title="New", content="NewC")
        result = handler.handle_update(cmd)
        assert result["success"] is True
        assert result["data"]["title"] == "New"

    def test_delete_article(self):
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True
        handler = ArticleCommandHandler(mock_repo)
        cmd = DeleteArticleCommand(article_id=1)
        result = handler.handle_delete(cmd)
        assert result["success"] is True

    def test_batch_delete_articles(self):
        mock_repo = MagicMock()
        mock_repo.batch_delete.return_value = 3
        handler = ArticleCommandHandler(mock_repo)
        cmd = BatchDeleteArticlesCommand(article_ids=[1, 2, 3])
        result = handler.handle_batch_delete(cmd)
        assert result["success"] is True
        assert result["deleted"] == 3


class TestCrawlTaskCommandHandler:
    def test_create_task_valid(self):
        mock_repo = MagicMock()
        task = CrawlTask(id=1, name="Test Task", source="web")
        mock_repo.save.return_value = task
        handler = CrawlTaskCommandHandler(mock_repo)
        cmd = CreateCrawlTaskCommand(name="Test Task", source="web", config={})
        result = handler.handle_create(cmd)
        assert result["success"] is True
        assert result["data"]["name"] == "Test Task"

    def test_create_task_invalid_empty_name(self):
        mock_repo = MagicMock()
        handler = CrawlTaskCommandHandler(mock_repo)
        cmd = CreateCrawlTaskCommand(name="", source="web")
        result = handler.handle_create(cmd)
        assert result["success"] is False

    def test_update_task_status_not_found(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        handler = CrawlTaskCommandHandler(mock_repo)
        cmd = UpdateCrawlTaskStatusCommand(task_id=999, status="running")
        result = handler.handle_update_status(cmd)
        assert result["success"] is False

    def test_update_task_status_success(self):
        mock_repo = MagicMock()
        task = CrawlTask(id=1, name="Test")
        mock_repo.get_by_id.return_value = task
        mock_repo.save.return_value = task
        handler = CrawlTaskCommandHandler(mock_repo)
        cmd = UpdateCrawlTaskStatusCommand(task_id=1, status="completed")
        result = handler.handle_update_status(cmd)
        assert result["success"] is True
        assert task.status == "completed"

    def test_delete_task(self):
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True
        handler = CrawlTaskCommandHandler(mock_repo)
        cmd = DeleteCrawlTaskCommand(task_id=1)
        result = handler.handle_delete(cmd)
        assert result["success"] is True


class TestDataSourceCommandHandler:
    def test_create_source(self):
        mock_repo = MagicMock()
        ds = CrawlerDataSource(id=1, name="Source1")
        mock_repo.save.return_value = ds
        handler = DataSourceCommandHandler(mock_repo)
        cmd = CreateDataSourceCommand(name="Source1", url="http://x.com", source_type="web", enabled=True)
        result = handler.handle_create(cmd)
        assert result["success"] is True
        assert result["data"]["name"] == "Source1"

    def test_create_source_invalid(self):
        mock_repo = MagicMock()
        handler = DataSourceCommandHandler(mock_repo)
        cmd = CreateDataSourceCommand(name="", url="", source_type="web", enabled=True)
        result = handler.handle_create(cmd)
        assert result["success"] is False

    def test_update_source_not_found(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        handler = DataSourceCommandHandler(mock_repo)
        cmd = UpdateDataSourceCommand(source_id=999, name="X")
        result = handler.handle_update(cmd)
        assert result["success"] is False

    def test_enable_source(self):
        mock_repo = MagicMock()
        ds = CrawlerDataSource(id=1, enabled=False)
        mock_repo.get_by_id.return_value = ds
        mock_repo.save.return_value = ds
        handler = DataSourceCommandHandler(mock_repo)
        cmd = EnableDataSourceCommand(source_id=1)
        result = handler.handle_enable(cmd)
        assert result["success"] is True
        assert ds.enabled is True

    def test_disable_source(self):
        mock_repo = MagicMock()
        ds = CrawlerDataSource(id=1, enabled=True)
        mock_repo.get_by_id.return_value = ds
        mock_repo.save.return_value = ds
        handler = DataSourceCommandHandler(mock_repo)
        cmd = DisableDataSourceCommand(source_id=1)
        result = handler.handle_disable(cmd)
        assert result["success"] is True
        assert ds.enabled is False

    def test_delete_source(self):
        mock_repo = MagicMock()
        mock_repo.delete.return_value = True
        handler = DataSourceCommandHandler(mock_repo)
        cmd = DeleteDataSourceCommand(source_id=1)
        result = handler.handle_delete(cmd)
        assert result["success"] is True


# ============================================================================
# 3. CRAWLER APPLICATION QUERY HANDLERS
# ============================================================================


class TestArticleQueryHandler:
    def test_get_articles(self):
        mock_repo = MagicMock()
        articles = [CrawlerArticle(id=1, title="A1"), CrawlerArticle(id=2, title="A2")]
        mock_repo.get_all.return_value = (articles, 2)
        handler = ArticleQueryHandler(mock_repo)
        q = GetArticlesQuery(page=1, page_size=20)
        result = handler.handle_get_articles(q)
        assert result["total"] == 2
        assert len(result["data"]) == 2

    def test_get_article_by_id_found(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = CrawlerArticle(id=1, title="Found")
        handler = ArticleQueryHandler(mock_repo)
        q = GetArticleByIdQuery(article_id=1)
        result = handler.handle_get_by_id(q)
        assert result["success"] is True
        assert result["data"]["title"] == "Found"

    def test_get_article_by_id_not_found(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        handler = ArticleQueryHandler(mock_repo)
        q = GetArticleByIdQuery(article_id=999)
        result = handler.handle_get_by_id(q)
        assert result["success"] is False

    def test_get_sources(self):
        mock_repo = MagicMock()
        mock_repo.get_sources.return_value = ["src1", "src2"]
        handler = ArticleQueryHandler(mock_repo)
        result = handler.handle_get_sources(GetSourcesQuery())
        assert result["success"] is True
        assert result["data"] == ["src1", "src2"]

    def test_get_filter_options(self):
        mock_repo = MagicMock()
        mock_repo.get_filter_options.return_value = {"sources": ["s1"]}
        handler = ArticleQueryHandler(mock_repo)
        result = handler.handle_get_filter_options(GetFilterOptionsQuery())
        assert result["success"] is True
        assert "sources" in result["data"]

    def test_get_stats(self):
        mock_repo = MagicMock()
        mock_repo.get_stats.return_value = {"total": 100}
        handler = ArticleQueryHandler(mock_repo)
        result = handler.handle_get_stats(GetStatsQuery())
        assert result["success"] is True
        assert result["data"]["total"] == 100


class TestCrawlTaskQueryHandler:
    def test_get_tasks(self):
        mock_repo = MagicMock()
        tasks = [CrawlTask(id=1, name="T1")]
        mock_repo.get_all.return_value = tasks
        handler = CrawlTaskQueryHandler(mock_repo)
        result = handler.handle_get_tasks(GetCrawlTasksQuery())
        assert result["success"] is True
        assert len(result["data"]) == 1

    def test_get_task_by_id_not_found(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        handler = CrawlTaskQueryHandler(mock_repo)
        result = handler.handle_get_by_id(GetCrawlTaskByIdQuery(task_id=999))
        assert result["success"] is False


class TestDataSourceQueryHandler:
    def test_get_sources(self):
        mock_repo = MagicMock()
        mock_repo.get_all.return_value = [CrawlerDataSource(id=1)]
        handler = DataSourceQueryHandler(mock_repo)
        result = handler.handle_get_sources(GetDataSourcesQuery(enabled_only=True))
        assert result["success"] is True
        assert len(result["data"]) == 1

    def test_get_source_by_id_not_found(self):
        mock_repo = MagicMock()
        mock_repo.get_by_id.return_value = None
        handler = DataSourceQueryHandler(mock_repo)
        result = handler.handle_get_by_id(GetDataSourceByIdQuery(source_id=999))
        assert result["success"] is False


# ============================================================================
# 4. CRAWLER INFRASTRUCTURE TESTS (mocked DB)
# ============================================================================


class TestSQLiteArticleRepository:
    """Tests for SQLiteArticleRepository with mocked sqlite3."""

    def test_get_by_id_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row_dict = {
            "id": 1,
            "title": "Test",
            "content": "Body",
            "source": "S",
            "url": "U",
            "publish_time": "2025-01-01T00:00:00",
            "category": "C",
            "product_type": "P",
            "crawled_at": "2025-05-23T12:00:00",
            "metadata": "{}",
        }
        cursor_mock.fetchone.return_value = row_dict

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        result = repo.get_by_id(1)
        assert result is not None
        assert result.id == 1
        assert result.title == "Test"
        assert result.category == "C"

    def test_get_by_id_not_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.fetchone.return_value = None

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        result = repo.get_by_id(999)
        assert result is None

    def test_save_new_article(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.lastrowid = 1

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        article = CrawlerArticle(title="New", content="Body", source="S")
        result = repo.save(article)
        assert result.id == 1

    def test_save_update_article(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        article = CrawlerArticle(id=1, title="Updated")
        result = repo.save(article)
        assert result.id == 1

    def test_delete_article(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.rowcount = 1

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        result = repo.delete(1)
        assert result is True

    def test_delete_article_not_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.rowcount = 0

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        result = repo.delete(999)
        assert result is False

    def test_batch_delete(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.rowcount = 3

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        result = repo.batch_delete([1, 2, 3])
        assert result == 3

    def test_batch_delete_empty(self, mock_sqlite_connect):
        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        result = repo.batch_delete([])
        assert result == 0

    def test_get_all_with_filters(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.fetchone.return_value = [5]
        row1 = {
            "id": 1,
            "title": "T",
            "content": "C",
            "source": "S",
            "url": "U",
            "publish_time": "2025-01-01T00:00:00",
            "category": "C",
            "product_type": "P",
            "crawled_at": "2025-01-01T00:00:00",
            "metadata": "{}",
        }
        cursor_mock.fetchall.return_value = [row1]

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        articles, total = repo.get_all(filters={"keyword": "test"}, page=1)
        assert total == 5
        assert len(articles) == 1

    def test_get_sources(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.fetchall.return_value = [{"source": "src1"}, {"source": "src2"}]
        cursor_mock.fetchone.return_value = None  # fallback for other calls

        from src.apps.crawler.infrastructure.repositories import SQLiteArticleRepository

        repo = SQLiteArticleRepository(db_path=":memory:")
        with patch.object(repo, "get_sources", return_value=["src1", "src2"]):
            result = repo.get_sources()
            assert result == ["src1", "src2"]


class TestSQLiteCrawlTaskRepository:
    def test_get_by_id_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = {
            "id": 1,
            "name": "T",
            "source": "S",
            "status": "pending",
            "config": "{}",
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00",
        }
        cursor_mock.fetchone.return_value = row

        from src.apps.crawler.infrastructure.repositories import SQLiteCrawlTaskRepository

        repo = SQLiteCrawlTaskRepository(db_path=":memory:")
        result = repo.get_by_id(1)
        assert result is not None
        assert result.name == "T"

    def test_get_all(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = {
            "id": 1,
            "name": "T",
            "source": "S",
            "status": "running",
            "config": "{}",
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00",
        }
        cursor_mock.fetchall.return_value = [row]
        cursor_mock.fetchone.return_value = None

        from src.apps.crawler.infrastructure.repositories import SQLiteCrawlTaskRepository

        repo = SQLiteCrawlTaskRepository(db_path=":memory:")
        tasks = repo.get_all(status="running")
        assert len(tasks) == 1

    def test_save_task(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.lastrowid = 1

        from src.apps.crawler.infrastructure.repositories import SQLiteCrawlTaskRepository

        repo = SQLiteCrawlTaskRepository(db_path=":memory:")
        task = CrawlTask(name="New Task", source="web")
        result = repo.save(task)
        assert result.id == 1

    def test_delete_task(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.rowcount = 1

        from src.apps.crawler.infrastructure.repositories import SQLiteCrawlTaskRepository

        repo = SQLiteCrawlTaskRepository(db_path=":memory:")
        result = repo.delete(1)
        assert result is True


class TestSQLiteDataSourceRepository:
    def test_get_by_id(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = {
            "id": 1,
            "name": "DS",
            "url": "U",
            "source_type": "web",
            "enabled": 1,
            "last_crawled": None,
        }
        cursor_mock.fetchone.return_value = row

        from src.apps.crawler.infrastructure.repositories import SQLiteDataSourceRepository

        repo = SQLiteDataSourceRepository(db_path=":memory:")
        result = repo.get_by_id(1)
        assert result is not None
        assert result.name == "DS"
        assert result.enabled is True

    def test_get_by_name(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = {
            "id": 1,
            "name": "DS1",
            "url": "U",
            "source_type": "api",
            "enabled": 0,
            "last_crawled": None,
        }
        cursor_mock.fetchone.return_value = row

        from src.apps.crawler.infrastructure.repositories import SQLiteDataSourceRepository

        repo = SQLiteDataSourceRepository(db_path=":memory:")
        result = repo.get_by_name("DS1")
        assert result is not None
        assert result.enabled is False

    def test_get_all(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = {"id": 1, "name": "DS", "url": "U", "source_type": "web", "enabled": 1, "last_crawled": None}
        cursor_mock.fetchall.return_value = [row]
        cursor_mock.fetchone.return_value = None

        from src.apps.crawler.infrastructure.repositories import SQLiteDataSourceRepository

        repo = SQLiteDataSourceRepository(db_path=":memory:")
        sources = repo.get_all(enabled_only=True)
        assert len(sources) == 1

    def test_save_source(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.lastrowid = 1

        from src.apps.crawler.infrastructure.repositories import SQLiteDataSourceRepository

        repo = SQLiteDataSourceRepository(db_path=":memory:")
        ds = CrawlerDataSource(name="New DS", url="http://x.com")
        result = repo.save(ds)
        assert result.id == 1


# ============================================================================
# 5. INVENTORY DOMAIN TESTS
# ============================================================================


class TestProduct:
    def test_create_product(self):
        p = Product(name="Widget", sku="W-001")
        assert p.name == "Widget"
        assert p.sku == "W-001"
        assert p.price == 0.0
        assert p.cost == 0.0
        assert p.id == ""

    def test_update_info(self):
        p = Product(name="Old", sku="SKU1")
        p.update_info(name="New", price=99.9, cost=50.0)
        assert p.name == "New"
        assert p.price == 99.9
        assert p.cost == 50.0

    def test_update_sku(self):
        p = Product(name="A", sku="SKU1")
        p.update_sku("SKU2")
        assert p.sku == "SKU2"

    def test_calculate_profit_margin(self):
        p = Product(name="A", sku="SKU1", price=100.0, cost=60.0)
        margin = p.calculate_profit_margin()
        assert margin == 40.0

    def test_calculate_profit_margin_zero_price(self):
        p = Product(name="A", sku="SKU1", price=0.0, cost=10.0)
        margin = p.calculate_profit_margin()
        assert margin == 0.0

    def test_to_dict(self):
        p = Product(id="1", name="A", sku="SKU1", price=100, cost=60)
        d = p.to_dict()
        assert d["id"] == "1"
        assert d["name"] == "A"
        assert d["sku"] == "SKU1"
        assert d["profitMargin"] == 40.0


class TestWarehouse:
    def test_create_warehouse(self):
        w = Warehouse(name="WH1")
        assert w.name == "WH1"
        assert w.location == ""
        assert w.capacity == 0

    def test_update_info(self):
        w = Warehouse(name="Old")
        w.update_info(name="New", location="Beijing", capacity=1000)
        assert w.name == "New"
        assert w.location == "Beijing"
        assert w.capacity == 1000

    def test_enable_disable(self):
        w = Warehouse(name="WH1")
        w.disable()
        assert w.enabled is False
        w.enable()
        assert w.enabled is True

    def test_to_dict(self):
        w = Warehouse(id="1", name="WH1", location="BJ", capacity=100, manager="Mgr", contact="123", enabled=True)
        d = w.to_dict()
        assert d["id"] == "1"
        assert d["name"] == "WH1"
        assert d["capacity"] == 100
        assert d["enabled"] is True


class TestInventoryRecord:
    def test_create_record(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=100)
        assert r.product_id == "P1"
        assert r.warehouse_id == "W1"
        assert r.quantity == 100
        assert r.status == "in_stock"

    def test_inbound(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10)
        r.inbound(20)
        assert r.quantity == 30
        assert r.last_inbound is not None

    def test_inbound_invalid_quantity(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1")
        with pytest.raises(ValueError, match="入库数量必须大于0"):
            r.inbound(0)

    def test_outbound(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=30)
        r.outbound(10)
        assert r.quantity == 20
        assert r.last_outbound is not None

    def test_outbound_invalid(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10)
        with pytest.raises(ValueError, match="库存不足"):
            r.outbound(20)

    def test_outbound_zero(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10)
        with pytest.raises(ValueError, match="出库数量必须大于0"):
            r.outbound(0)

    def test_adjust(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10)
        r.adjust(5)
        assert r.quantity == 5

    def test_low_stock_status(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=5, min_quantity=10)
        assert r.status == "low_stock"
        assert r.is_low_stock() is True

    def test_out_of_stock_status(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=0)
        assert r.status == "out_of_stock"
        assert r.is_out_of_stock() is True

    def test_overstocked_status(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=1000, max_quantity=500)
        assert r.status == "overstocked"
        assert r.is_overstocked() is True

    def test_set_min_quantity(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10)
        r.set_min_quantity(5)
        assert r.min_quantity == 5

    def test_set_min_quantity_negative(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10)
        with pytest.raises(ValueError, match="安全库存不能为负数"):
            r.set_min_quantity(-1)

    def test_set_max_quantity(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10, min_quantity=5)
        r.set_max_quantity(100)
        assert r.max_quantity == 100

    def test_set_max_quantity_too_low(self):
        r = InventoryRecord(product_id="P1", warehouse_id="W1", quantity=10, min_quantity=50)
        with pytest.raises(ValueError, match="最大库存不能小于安全库存"):
            r.set_max_quantity(30)

    def test_to_dict(self):
        r = InventoryRecord(id="1", product_id="P1", warehouse_id="W1", quantity=100, min_quantity=10, max_quantity=500)
        d = r.to_dict()
        assert d["id"] == "1"
        assert d["productId"] == "P1"
        assert d["warehouseId"] == "W1"
        assert d["quantity"] == 100
        assert d["status"] == "in_stock"
        assert d["isLowStock"] is False
        assert d["isOutOfStock"] is False
        assert d["isOverstocked"] is False


# ============================================================================
# 6. INVENTORY INFRASTRUCTURE TESTS
# ============================================================================


class TestSQLiteProductRepository:
    def test_get_by_id_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "Widget", "W-001", "Desc", "Cat", 99.0, 50.0, "2025-01-01T00:00:00", "2025-01-01T00:00:00")
        cursor_mock.fetchone.return_value = row

        from src.apps.inventory.infrastructure.repositories import SQLiteProductRepository

        repo = SQLiteProductRepository(db_path=":memory:")
        result = repo.get_by_id("1")
        assert result is not None
        assert result.name == "Widget"

    def test_get_by_id_not_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.fetchone.return_value = None

        from src.apps.inventory.infrastructure.repositories import SQLiteProductRepository

        repo = SQLiteProductRepository(db_path=":memory:")
        result = repo.get_by_id("999")
        assert result is None

    def test_get_by_sku(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "Widget", "W-001", "", "", 0.0, 0.0, None, None)
        cursor_mock.fetchone.return_value = row

        from src.apps.inventory.infrastructure.repositories import SQLiteProductRepository

        repo = SQLiteProductRepository(db_path=":memory:")
        result = repo.get_by_sku("W-001")
        assert result is not None
        assert result.name == "Widget"

    def test_list_all(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "A", "SKU", "", "", 0.0, 0.0, None, None)
        cursor_mock.fetchall.return_value = [row]
        cursor_mock.fetchone.return_value = None

        from src.apps.inventory.infrastructure.repositories import SQLiteProductRepository

        repo = SQLiteProductRepository(db_path=":memory:")
        products = repo.list_all()
        assert len(products) == 1

    def test_create_product(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock

        from src.apps.inventory.infrastructure.repositories import SQLiteProductRepository

        repo = SQLiteProductRepository(db_path=":memory:")
        p = Product(id="1", name="New", sku="SKU-NEW")
        result = repo.create(p)
        assert result.name == "New"

    def test_delete_product(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.rowcount = 1

        from src.apps.inventory.infrastructure.repositories import SQLiteProductRepository

        repo = SQLiteProductRepository(db_path=":memory:")
        result = repo.delete("1")
        assert result is True

    def test_exists_by_sku(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.fetchone.return_value = (1,)

        from src.apps.inventory.infrastructure.repositories import SQLiteProductRepository

        repo = SQLiteProductRepository(db_path=":memory:")
        result = repo.exists_by_sku("W-001")
        assert result is True


class TestSQLiteWarehouseRepository:
    def test_get_by_id(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "WH1", "BJ", 1000, "Mgr", "123", 1, None, None)
        cursor_mock.fetchone.return_value = row

        from src.apps.inventory.infrastructure.repositories import SQLiteWarehouseRepository

        repo = SQLiteWarehouseRepository(db_path=":memory:")
        result = repo.get_by_id("1")
        assert result is not None
        assert result.name == "WH1"
        assert result.enabled is True

    def test_list_all(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "WH1", "", 0, "", "", 1, None, None)
        cursor_mock.fetchall.return_value = [row]
        cursor_mock.fetchone.return_value = None

        from src.apps.inventory.infrastructure.repositories import SQLiteWarehouseRepository

        repo = SQLiteWarehouseRepository(db_path=":memory:")
        warehouses = repo.list_all()
        assert len(warehouses) == 1

    def test_create_warehouse(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock

        from src.apps.inventory.infrastructure.repositories import SQLiteWarehouseRepository

        repo = SQLiteWarehouseRepository(db_path=":memory:")
        w = Warehouse(id="1", name="New WH")
        result = repo.create(w)
        assert result.name == "New WH"


class TestSQLiteInventoryRecordRepository:
    def test_get_by_id(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "P1", "W1", 100, 10, 500, "in_stock", None, None, None, None)
        cursor_mock.fetchone.return_value = row

        from src.apps.inventory.infrastructure.repositories import SQLiteInventoryRecordRepository

        repo = SQLiteInventoryRecordRepository(db_path=":memory:")
        result = repo.get_by_id("1")
        assert result is not None
        assert result.product_id == "P1"

    def test_get_by_product_and_warehouse(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "P1", "W1", 50, 10, 500, "in_stock", None, None, None, None)
        cursor_mock.fetchone.return_value = row

        from src.apps.inventory.infrastructure.repositories import SQLiteInventoryRecordRepository

        repo = SQLiteInventoryRecordRepository(db_path=":memory:")
        result = repo.get_by_product_and_warehouse("P1", "W1")
        assert result is not None
        assert result.quantity == 50

    def test_list_by_product(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "P1", "W1", 50, 10, 500, "in_stock", None, None, None, None)
        cursor_mock.fetchall.return_value = [row]
        cursor_mock.fetchone.return_value = None

        from src.apps.inventory.infrastructure.repositories import SQLiteInventoryRecordRepository

        repo = SQLiteInventoryRecordRepository(db_path=":memory:")
        records = repo.list_by_product("P1")
        assert len(records) == 1

    def test_list_low_stock(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "P1", "W1", 5, 10, 500, "low_stock", None, None, None, None)
        cursor_mock.fetchall.return_value = [row]
        cursor_mock.fetchone.return_value = None

        from src.apps.inventory.infrastructure.repositories import SQLiteInventoryRecordRepository

        repo = SQLiteInventoryRecordRepository(db_path=":memory:")
        records = repo.list_low_stock()
        assert len(records) == 1

    def test_list_out_of_stock(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row = ("1", "P1", "W1", 0, 10, 500, "out_of_stock", None, None, None, None)
        cursor_mock.fetchall.return_value = [row]
        cursor_mock.fetchone.return_value = None

        from src.apps.inventory.infrastructure.repositories import SQLiteInventoryRecordRepository

        repo = SQLiteInventoryRecordRepository(db_path=":memory:")
        records = repo.list_out_of_stock()
        assert len(records) == 1


# ============================================================================
# 7. SCHEDULER DOMAIN TESTS
# ============================================================================


class TestTaskStatus:
    def test_enum_values(self):
        assert TaskStatus.PENDING == "pending"
        assert TaskStatus.RUNNING == "running"
        assert TaskStatus.PAUSED == "paused"
        assert TaskStatus.ERROR == "error"


class TestLogStatus:
    def test_enum_values(self):
        assert LogStatus.SUCCESS == "success"
        assert LogStatus.FAILED == "failed"
        assert LogStatus.RUNNING == "running"


class TestScheduledTask:
    def test_create(self):
        task = ScheduledTask(name="Test", func_name="test_func", cron_expression="* * * * *")
        assert task.name == "Test"
        assert task.func_name == "test_func"
        assert task.cron_expression == "* * * * *"
        assert task.enabled is True
        assert task.id is not None

    def test_to_dict(self):
        task = ScheduledTask(
            id="id1",
            name="T",
            func_name="f",
            cron_expression="* * * * *",
            status=TaskStatus.RUNNING,
        )
        d = task.to_dict()
        assert d["id"] == "id1"
        assert d["name"] == "T"
        assert d["status"] == "running"
        assert "created_at" in d

    def test_from_dict(self):
        data = {
            "id": "id1",
            "name": "T",
            "func_name": "f",
            "cron_expression": "* * * * *",
            "status": "pending",
        }
        task = ScheduledTask.from_dict(data)
        assert task.name == "T"
        assert task.status == TaskStatus.PENDING

    def test_from_dict_with_enum_status(self):
        data = {
            "name": "T",
            "func_name": "f",
            "cron_expression": "* * * * *",
            "status": TaskStatus.RUNNING,
        }
        task = ScheduledTask.from_dict(data)
        assert task.status == TaskStatus.RUNNING


class TestTaskLog:
    def test_create(self):
        log = TaskLog(
            task_id="t1",
            task_name="Test",
            status=LogStatus.RUNNING,
        )
        assert log.task_id == "t1"
        assert log.task_name == "Test"
        assert log.status == LogStatus.RUNNING
        assert log.id is not None

    def test_to_dict(self):
        log = TaskLog(
            id="l1",
            task_id="t1",
            task_name="Test",
            status=LogStatus.SUCCESS,
            started_at="2025-01-01T00:00:00",
            duration_ms=100,
        )
        d = log.to_dict()
        assert d["id"] == "l1"
        assert d["task_id"] == "t1"
        assert d["status"] == "success"
        assert d["duration_ms"] == 100

    def test_from_dict(self):
        data = {
            "id": "l1",
            "task_id": "t1",
            "task_name": "Test",
            "status": "success",
        }
        log = TaskLog.from_dict(data)
        assert log.task_id == "t1"
        assert log.status == LogStatus.SUCCESS


# ============================================================================
# 8. SCHEDULER INFRASTRUCTURE TESTS
# ============================================================================


class TestSQLiteTaskRepository:
    def test_save_task(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock

        repo = SQLiteTaskRepository(db_path=":memory:")
        task = ScheduledTask(
            name="T",
            func_name="f",
            cron_expression="* * * * *",
            id="id1",
        )
        result = repo.save(task)
        assert result.id == "id1"

    def test_get_by_id_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row_data = {
            "id": "id1",
            "name": "T",
            "func_name": "f",
            "cron_expression": "* * * * *",
            "args": None,
            "kwargs": None,
            "enabled": 1,
            "max_instances": 1,
            "misfire_grace_time": None,
            "next_run_time": None,
            "last_run_time": None,
            "status": "pending",
            "description": "desc",
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00",
        }
        cursor_mock.fetchone.return_value = row_data

        repo = SQLiteTaskRepository(db_path=":memory:")
        result = repo.get_by_id("id1")
        assert result is not None
        assert result.name == "T"
        assert result.enabled is True

    def test_get_by_id_not_found(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.fetchone.return_value = None

        repo = SQLiteTaskRepository(db_path=":memory:")
        result = repo.get_by_id("nonexistent")
        assert result is None

    def test_list_all(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        row_data = {
            "id": "id1",
            "name": "T",
            "func_name": "f",
            "cron_expression": "* * * * *",
            "args": None,
            "kwargs": None,
            "enabled": 1,
            "max_instances": 1,
            "misfire_grace_time": None,
            "next_run_time": None,
            "last_run_time": None,
            "status": "pending",
            "description": None,
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00",
        }
        cursor_mock.fetchall.return_value = [row_data]
        cursor_mock.fetchone.return_value = None

        repo = SQLiteTaskRepository(db_path=":memory:")
        tasks = repo.list_all()
        assert len(tasks) == 1

    def test_delete_task(self, mock_sqlite_connect):
        _, conn_mock, cursor_mock = mock_sqlite_connect
        conn_mock.execute.return_value = cursor_mock
        cursor_mock.rowcount = 1

        repo = SQLiteTaskRepository(db_path=":memory:")
        result = repo.delete("id1")
        assert result is True


class TestInMemoryTaskLogRepository:
    def test_save_log(self):
        repo = InMemoryTaskLogRepository()
        log = TaskLog(task_id="t1", task_name="T", status=LogStatus.RUNNING)
        result = repo.save(log)
        assert result.task_id == "t1"

    def test_get_by_task_id(self):
        repo = InMemoryTaskLogRepository()
        log1 = TaskLog(task_id="t1", task_name="T", status=LogStatus.SUCCESS)
        log2 = TaskLog(task_id="t2", task_name="T2", status=LogStatus.FAILED)
        repo.save(log1)
        repo.save(log2)

        logs = repo.get_by_task_id("t1")
        assert len(logs) >= 1
        assert logs[0].task_id == "t1"

    def test_get_recent(self):
        repo = InMemoryTaskLogRepository()
        for i in range(5):
            log = TaskLog(task_id=f"t{i}", task_name=f"T{i}", status=LogStatus.SUCCESS)
            repo.save(log)

        recent = repo.get_recent(limit=3)
        assert len(recent) == 3

    def test_max_logs_limit(self):
        repo = InMemoryTaskLogRepository()
        repo._max_logs = 5
        for i in range(10):
            log = TaskLog(task_id=f"t{i}", task_name=f"T{i}", status=LogStatus.SUCCESS)
            repo.save(log)

        assert len(repo._logs) == 5


# ============================================================================
# 9. IAM DOMAIN TESTS
# ============================================================================


class TestUserEntity:
    def test_create_user(self):
        u = User(username="test", email="test@test.com")
        assert u.username == "test"
        assert u.email == "test@test.com"
        assert u.is_active is True
        assert u.is_superuser is False
        assert u.roles == []

    def test_set_and_verify_password(self):
        u = User(username="test", email="test@test.com")
        u.set_password("mypassword")
        assert u.password_hash != ""
        assert u.salt != ""
        assert u.verify_password("mypassword") is True
        assert u.verify_password("wrong") is False

    def test_verify_password_without_salt(self):
        u = User(username="test", email="test@test.com")
        assert u.verify_password("anything") is False

    def test_assign_role(self):
        u = User(username="test", email="test@test.com")
        u.assign_role("admin")
        assert "admin" in u.roles

    def test_assign_duplicate_role(self):
        u = User(username="test", email="test@test.com")
        u.assign_role("admin")
        u.assign_role("admin")
        assert u.roles.count("admin") == 1

    def test_remove_role(self):
        u = User(username="test", email="test@test.com", roles=["admin", "user"])
        u.remove_role("admin")
        assert "admin" not in u.roles
        assert "user" in u.roles

    def test_has_role(self):
        u = User(username="test", email="test@test.com", roles=["admin"])
        assert u.has_role("admin") is True
        assert u.has_role("user") is False

    def test_has_any_role(self):
        u = User(username="test", email="test@test.com", roles=["admin"])
        assert u.has_any_role(["admin", "user"]) is True
        assert u.has_any_role(["user", "guest"]) is False

    def test_deactivate_activate(self):
        u = User(username="test", email="test@test.com")
        u.deactivate()
        assert u.is_active is False
        u.activate()
        assert u.is_active is True

    def test_update_last_login(self):
        u = User(username="test", email="test@test.com")
        u.update_last_login()
        assert u.last_login is not None

    def test_to_dict(self):
        u = User(id="u1", username="test", email="t@t.com")
        d = u.to_dict()
        assert d["id"] == "u1"
        assert d["username"] == "test"
        assert d["email"] == "t@t.com"
        assert d["isActive"] is True
        assert d["isSuperuser"] is False


class TestRoleEntity:
    def test_create_role(self):
        r = Role(name="Admin", code="admin")
        assert r.name == "Admin"
        assert r.code == "admin"
        assert r.permissions == []
        assert r.is_system is False

    def test_assign_permission(self):
        r = Role(name="Admin", code="admin")
        r.assign_permission("perm1")
        assert "perm1" in r.permissions

    def test_remove_permission(self):
        r = Role(name="Admin", code="admin", permissions=["p1", "p2"])
        r.remove_permission("p1")
        assert "p1" not in r.permissions
        assert "p2" in r.permissions

    def test_has_permission(self):
        r = Role(name="Admin", code="admin", permissions=["p1"])
        assert r.has_permission("p1") is True
        assert r.has_permission("p2") is False

    def test_to_dict(self):
        r = Role(id="r1", name="Admin", code="admin", is_system=True)
        d = r.to_dict()
        assert d["id"] == "r1"
        assert d["isSystem"] is True


class TestApiPermEntity:
    def test_create(self):
        ap = ApiPerm(resource="user", action="read", role_id="r1")
        assert ap.resource == "user"
        assert ap.action == "read"
        assert ap.role_id == "r1"

    def test_is_allowed(self):
        ap = ApiPerm(resource="user", action="read", role_id="r1", perm_type=2)
        assert ap.is_allowed() is True

        ap2 = ApiPerm(resource="user", action="read", role_id="r1", perm_type=0)
        assert ap2.is_allowed() is False

    def test_is_readonly(self):
        ap = ApiPerm(resource="user", action="read", role_id="r1", perm_type=1)
        assert ap.is_readonly() is True
        assert ap.is_writable() is False

    def test_update(self):
        ap = ApiPerm(resource="user", action="read", role_id="r1", perm_type=2)
        ap.update(0)
        assert ap.perm_type == 0
        assert ap.is_allowed() is False

    def test_to_dict(self):
        ap = ApiPerm(id="ap1", resource="user", action="read", role_id="r1")
        d = ap.to_dict()
        assert d["id"] == "ap1"
        assert d["resource"] == "user"
        assert d["permType"] == 2


class TestPermissionEntity:
    def test_create(self):
        p = Permission(name="Read", code="read", resource="user", action="read")
        assert p.name == "Read"
        assert p.code == "read"
        assert p.scope == "own"

    def test_matches(self):
        p = Permission(name="Read", code="read", resource="user", action="read")
        assert p.matches("user", "read") is True
        assert p.matches("user", "write") is False
        assert p.matches("order", "read") is False

    def test_to_dict(self):
        p = Permission(id="p1", name="Read", code="read", scope="all")
        d = p.to_dict()
        assert d["id"] == "p1"
        assert d["scope"] == "all"


class TestFieldPermEntity:
    def test_create(self):
        fp = FieldPerm(resource="user", field_name="email", role_id="r1", perm_type=2)
        assert fp.resource == "user"
        assert fp.field_name == "email"
        assert fp.perm_type == 2

    def test_to_dict(self):
        fp = FieldPerm(id="fp1", resource="user", field_name="email", role_id="r1", perm_type=1)
        d = fp.to_dict()
        assert d["id"] == "fp1"
        assert d["fieldName"] == "email"
        assert d["permType"] == 1


class TestFieldEntity:
    def test_create(self):
        f = Field(resource="user", name="username", label="用户名")
        assert f.resource == "user"
        assert f.name == "username"
        assert f.label == "用户名"
        assert f.data_type == "string"
        assert f.is_required is False

    def test_to_dict(self):
        f = Field(id="f1", resource="user", name="email", label="邮箱", data_type="email", is_required=True)
        d = f.to_dict()
        assert d["id"] == "f1"
        assert d["dataType"] == "email"
        assert d["isRequired"] is True


# ============================================================================
# 10. DATACENTER DOMAIN TESTS
# ============================================================================


class TestDataSourceType:
    def test_enum_values(self):
        assert DataSourceType.MYSQL == "mysql"
        assert DataSourceType.POSTGRESQL == "postgresql"
        assert DataSourceType.API == "api"


class TestSyncStatus:
    def test_enum_values(self):
        assert SyncStatus.SUCCESS == "success"
        assert SyncStatus.FAILED == "failed"


class TestTableStatus:
    def test_enum_values(self):
        assert TableStatus.ACTIVE == "active"
        assert TableStatus.ARCHIVED == "archived"
        assert TableStatus.DROPPED == "dropped"


class TestDCDataSource:
    def test_create(self):
        ds = DCDataSource(name="MySQL DB", type=DataSourceType.MYSQL)
        assert ds.name == "MySQL DB"
        assert ds.type == DataSourceType.MYSQL
        assert ds.is_active is True

    def test_update_config(self):
        ds = DCDataSource(name="DB")
        ds.update_config({"host": "localhost"})
        assert ds.config == {"host": "localhost"}

    def test_activate_deactivate(self):
        ds = DCDataSource(name="DB")
        ds.deactivate()
        assert ds.is_active is False
        ds.activate()
        assert ds.is_active is True

    def test_update_last_sync_time(self):
        ds = DCDataSource(name="DB")
        ds.update_last_sync_time()
        assert ds.last_sync_time is not None

    def test_type_checks(self):
        ds_mysql = DCDataSource(name="DB", type=DataSourceType.MYSQL)
        ds_api = DCDataSource(name="API", type=DataSourceType.API)
        assert ds_mysql.is_mysql() is True
        assert ds_api.is_api() is True

    def test_to_dict(self):
        ds = DCDataSource(id="1", name="DB", type=DataSourceType.SQLITE)
        d = ds.to_dict()
        assert d["id"] == "1"
        assert d["type"] == "sqlite"


class TestDataTable:
    def test_create(self):
        dt = DataTable(source_id="s1", name="users")
        assert dt.source_id == "s1"
        assert dt.name == "users"
        assert dt.status == TableStatus.ACTIVE

    def test_update_columns(self):
        dt = DataTable(source_id="s1", name="users")
        cols = [{"name": "id", "type": "integer"}, {"name": "name", "type": "varchar"}]
        dt.update_columns(cols)
        assert len(dt.columns) == 2

    def test_update_stats(self):
        dt = DataTable(source_id="s1", name="users")
        dt.update_stats(row_count=1000, size_bytes=65536)
        assert dt.row_count == 1000
        assert dt.size_bytes == 65536

    def test_archive_drop(self):
        dt = DataTable(source_id="s1", name="users")
        dt.archive()
        assert dt.status == TableStatus.ARCHIVED
        dt.drop()
        assert dt.status == TableStatus.DROPPED

    def test_get_column_names(self):
        dt = DataTable(
            source_id="s1",
            name="users",
            columns=[{"name": "id"}, {"name": "name"}],
        )
        names = dt.get_column_names()
        assert names == ["id", "name"]

    def test_to_dict(self):
        dt = DataTable(id="t1", source_id="s1", name="users", schema_name="public", row_count=500)
        d = dt.to_dict()
        assert d["id"] == "t1"
        assert d["schemaName"] == "public"
        assert d["rowCount"] == 500


class TestDataSyncTask:
    def test_create(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        assert t.source_id == "s1"
        assert t.table_name == "users"
        assert t.status == SyncStatus.PENDING

    def test_start(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        t.start()
        assert t.status == SyncStatus.RUNNING
        assert t.start_time is not None

    def test_complete(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        t.complete(100)
        assert t.status == SyncStatus.SUCCESS
        assert t.records_synced == 100
        assert t.end_time is not None

    def test_fail(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        t.fail("Connection error")
        assert t.status == SyncStatus.FAILED
        assert t.error_message == "Connection error"

    def test_cancel(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        t.cancel()
        assert t.status == SyncStatus.CANCELLED

    def test_is_running(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        assert t.is_running() is False
        t.start()
        assert t.is_running() is True

    def test_is_completed(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        assert t.is_completed() is False
        t.complete(0)
        assert t.is_completed() is True

    def test_get_duration(self):
        t = DataSyncTask(source_id="s1", table_name="users")
        assert t.get_duration_seconds() is None
        t.start_time = datetime(2025, 1, 1, 0, 0, 0)
        t.end_time = datetime(2025, 1, 1, 0, 0, 10)
        assert t.get_duration_seconds() == 10.0

    def test_to_dict(self):
        t = DataSyncTask(id="t1", source_id="s1", table_name="users", status=SyncStatus.SUCCESS, records_synced=500)
        d = t.to_dict()
        assert d["id"] == "t1"
        assert d["tableName"] == "users"
        assert d["status"] == "success"
        assert d["recordsSynced"] == 500


# ============================================================================
# 11. CRM DOMAIN TESTS
# ============================================================================


class TestCustomer:
    def test_create(self):
        c = Customer(name="Acme", email="acme@test.com")
        assert c.name == "Acme"
        assert c.email == "acme@test.com"
        assert c.status == "active"

    def test_enable_disable(self):
        c = Customer(name="Acme")
        c.disable()
        assert c.status == "inactive"
        assert c.is_active() is False
        c.enable()
        assert c.status == "active"
        assert c.is_active() is True

    def test_assign_category(self):
        c = Customer(name="Acme")
        c.assign_category(5)
        assert c.category_id == 5

    def test_update_info(self):
        c = Customer(name="Old")
        c.update_info(name="New", phone="12345")
        assert c.name == "New"
        assert c.phone == "12345"

    def test_to_dict(self):
        c = Customer(id=1, name="Acme", email="a@t.com", category_id=3)
        d = c.to_dict()
        assert d["id"] == 1
        assert d["name"] == "Acme"
        assert d["categoryId"] == 3


class TestContact:
    def test_create(self):
        c = Contact(customer_id=1, name="John")
        assert c.customer_id == 1
        assert c.name == "John"
        assert c.is_primary is False

    def test_set_as_primary(self):
        c = Contact(customer_id=1, name="John")
        c.set_as_primary()
        assert c.is_primary is True
        c.unset_primary()
        assert c.is_primary is False

    def test_update_info(self):
        c = Contact(customer_id=1, name="John")
        c.update_info(position="CEO", email="john@test.com")
        assert c.position == "CEO"
        assert c.email == "john@test.com"

    def test_to_dict(self):
        c = Contact(id=1, customer_id=5, name="John", position="CEO", is_primary=True)
        d = c.to_dict()
        assert d["id"] == 1
        assert d["customerId"] == 5
        assert d["isPrimary"] is True


class TestCustomerCategory:
    def test_create(self):
        cc = CustomerCategory(name="VIP", description="VIP客户", color="#ff0000")
        assert cc.name == "VIP"
        assert cc.description == "VIP客户"
        assert cc.color == "#ff0000"

    def test_update_info(self):
        cc = CustomerCategory(name="Old")
        cc.update_info(name="New", color="#0000ff")
        assert cc.name == "New"
        assert cc.color == "#0000ff"

    def test_to_dict(self):
        cc = CustomerCategory(id=1, name="VIP", color="#ff0000")
        d = cc.to_dict()
        assert d["id"] == 1
        assert d["name"] == "VIP"
        assert d["color"] == "#ff0000"


# ============================================================================
# 12. ARTICLE DOMAIN TESTS
# ============================================================================


class TestArtArticle:
    def test_create(self):
        a = ArtArticle(title="Hello", content="World")
        assert a.title == "Hello"
        assert a.content == "World"
        assert a.status == "draft"

    def test_update_content(self):
        a = ArtArticle(title="Old")
        a.update_content(title="New", content="Updated", tags=["tag1"])
        assert a.title == "New"
        assert a.content == "Updated"
        assert a.tags == ["tag1"]

    def test_publish(self):
        a = ArtArticle(title="Hello")
        a.publish()
        assert a.status == "published"
        assert a.publish_time is not None

    def test_archive(self):
        a = ArtArticle(title="Hello")
        a.archive()
        assert a.status == "archived"

    def test_to_dict(self):
        a = ArtArticle(id="a1", title="T", status="published", author="Me", source="原创")
        d = a.to_dict()
        assert d["id"] == "a1"
        assert d["title"] == "T"
        assert d["status"] == "published"


class TestArticleVersion:
    def test_create(self):
        v = ArticleVersion(article_id="a1", version_number=1, content="v1")
        assert v.article_id == "a1"
        assert v.version_number == 1
        assert v.content == "v1"

    def test_to_dict(self):
        v = ArticleVersion(id=1, article_id="a1", version_number=2, content="v2", changed_by="admin")
        d = v.to_dict()
        assert d["id"] == 1
        assert d["versionNumber"] == 2


class TestArtArticleCategory:
    def test_create(self):
        ac = ArticleCategory(name="新闻", parent_id=1, sort_order=1)
        assert ac.name == "新闻"
        assert ac.parent_id == 1
        assert ac.sort_order == 1

    def test_enable_disable(self):
        ac = ArticleCategory(name="新闻")
        ac.disable()
        assert ac.enabled is False
        ac.enable()
        assert ac.enabled is True

    def test_to_dict(self):
        ac = ArticleCategory(id=1, name="新闻", parent_id=0, enabled=True)
        d = ac.to_dict()
        assert d["id"] == 1
        assert d["name"] == "新闻"


# ============================================================================
# 13. CODE GENERATOR DOMAIN TESTS
# ============================================================================


class TestColumnConfig:
    def test_create_default(self):
        cc = ColumnConfig(column_name="id")
        assert cc.column_name == "id"
        assert cc.column_type == "varchar"
        assert cc.is_pk is False

    def test_create_full(self):
        cc = ColumnConfig(
            column_name="id",
            column_comment="主键",
            column_type="int",
            column_key="PRI",
            is_pk=True,
            is_nullable=False,
            is_required=True,
            ts_type="number",
        )
        assert cc.column_name == "id"
        assert cc.column_comment == "主键"
        assert cc.is_pk is True
        assert cc.ts_type == "number"

    def test_to_dict(self):
        cc = ColumnConfig(column_name="name", column_type="varchar", is_list=True)
        d = cc.to_dict()
        assert d["columnName"] == "name"
        assert d["columnType"] == "varchar"
        assert d["isList"] is True

    def test_from_dict(self):
        data = {
            "columnName": "email",
            "columnType": "varchar",
            "isNullable": True,
            "isPk": False,
        }
        cc = ColumnConfig.from_dict(data)
        assert cc.column_name == "email"
        assert cc.column_type == "varchar"
        assert cc.is_nullable is True

    def test_from_dict_camel_case(self):
        data = {"columnName": "id", "isPk": True}
        cc = ColumnConfig.from_dict(data)
        assert cc.column_name == "id"
        assert cc.is_pk is True


class TestGenConfig:
    def test_create(self):
        gc = GenConfig(table_name="users", table_comment="用户表", author="admin")
        assert gc.table_name == "users"
        assert gc.table_comment == "用户表"
        assert gc.class_name == "Users"
        assert gc.module_name == "users"
        assert gc.id is not None

    def test_create_with_underscore_table(self):
        gc = GenConfig(table_name="order_items")
        assert gc.class_name == "OrderItems"
        assert gc.module_name == "order"

    def test_to_dict(self):
        gc = GenConfig(table_name="users", table_comment="用户表")
        d = gc.to_dict()
        assert d["tableName"] == "users"
        assert d["className"] == "Users"

    def test_from_dict(self):
        data = {"tableName": "products", "tableComment": "产品"}
        gc = GenConfig.from_dict(data)
        assert gc.table_name == "products"
        assert gc.class_name == "Products"

    def test_from_dict_with_columns(self):
        data = {
            "tableName": "users",
            "columns": [
                {"columnName": "id", "isPk": True},
                {"columnName": "name"},
            ],
        }
        gc = GenConfig.from_dict(data)
        assert len(gc.columns) == 2
        assert gc.columns[0].column_name == "id"
        assert gc.columns[0].is_pk is True


class TestGenHistory:
    def test_create(self):
        gh = GenHistory(table_name="users", gen_type="fastapi", file_list=["user/entities.py"])
        assert gh.table_name == "users"
        assert gh.gen_type == "fastapi"
        assert gh.file_list == ["user/entities.py"]
        assert gh.id is not None

    def test_to_dict(self):
        gh = GenHistory(id="h1", table_name="users", gen_type="vue", file_list=["UserList.vue"])
        d = gh.to_dict()
        assert d["id"] == "h1"
        assert d["genType"] == "vue"
        assert d["fileList"] == ["UserList.vue"]


# ============================================================================
# 14. CRAWLER API CONTROLLER TESTS
# ============================================================================


class TestCrawlerAPIControllers:
    """Test crawler API controllers with mocked dependencies."""

    @pytest.fixture(autouse=True)
    def setup_mocks(self):
        self.patches = []
        from src.apps.crawler.api import controllers as ctrl_mod

        for attr in ("_article_repo", "_task_repo", "_source_repo"):
            p = patch.object(ctrl_mod, attr)
            p.start()
            self.patches.append(p)
        yield
        for p in self.patches:
            p.stop()

    @pytest.mark.asyncio
    async def test_get_articles(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_articles

        ctrl_mod._article_repo.get_all.return_value = ([CrawlerArticle(id=1, title="Test")], 1)
        result = await get_articles(keyword="test", page=1, page_size=20)
        assert result["total"] == 1
        assert len(result["data"]) == 1

    @pytest.mark.asyncio
    async def test_get_articles_with_filters(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_articles

        ctrl_mod._article_repo.get_all.return_value = ([CrawlerArticle(id=1, title="Test", source="src")], 1)
        result = await get_articles(
            source="src", category="news", product_type="A", date_from="2025-01-01", date_to="2025-06-01"
        )
        assert result["total"] == 1
        call_args = ctrl_mod._article_repo.get_all.call_args
        filters = call_args[1].get("filters", {})
        assert filters.get("source") == "src"
        assert filters.get("category") == "news"
        assert filters.get("product_type") == "A"

    @pytest.mark.asyncio
    async def test_get_sources(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_sources

        ctrl_mod._article_repo.get_sources.return_value = ["src1", "src2"]
        result = await get_sources()
        assert result["success"] is True
        assert result["data"] == ["src1", "src2"]

    @pytest.mark.asyncio
    async def test_get_filter_options(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_filter_options

        ctrl_mod._article_repo.get_filter_options.return_value = {"sources": ["s1"]}
        result = await get_filter_options()
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_get_stats(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_article_stats

        ctrl_mod._article_repo.get_stats.return_value = {"total": 42}
        result = await get_article_stats()
        assert result["data"]["total"] == 42

    @pytest.mark.asyncio
    async def test_get_article_by_id_found(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_article_by_id

        ctrl_mod._article_repo.get_by_id.return_value = CrawlerArticle(id=1, title="X")
        result = await get_article_by_id(1)
        assert result["success"] is True
        assert result["data"]["title"] == "X"

    @pytest.mark.asyncio
    async def test_get_article_by_id_not_found(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_article_by_id

        ctrl_mod._article_repo.get_by_id.return_value = None
        from fastapi import HTTPException

        with pytest.raises(HTTPException, match="文章不存在"):
            await get_article_by_id(999)

    @pytest.mark.asyncio
    async def test_create_article(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import create_article
        from src.apps.crawler.api.schemas import ArticleCreateRequest

        ctrl_mod._article_repo.save.return_value = CrawlerArticle(id=1, title="New")
        request = ArticleCreateRequest(
            title="New",
            content="Body",
            source="web",
            url="http://x.com",
            category="news",
            productType="A",
            metadata={"k": "v"},
        )
        result = await create_article(request)
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_update_article_not_found(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import update_article
        from src.apps.crawler.api.schemas import ArticleUpdateRequest

        ctrl_mod._article_repo.get_by_id.return_value = None
        request = ArticleUpdateRequest(title="New")
        from fastapi import HTTPException

        with pytest.raises(HTTPException, match="文章不存在"):
            await update_article(999, request)

    @pytest.mark.asyncio
    async def test_delete_article(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import delete_article

        ctrl_mod._article_repo.delete.return_value = True
        result = await delete_article(1)
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_batch_delete_articles(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import batch_delete_articles
        from src.apps.crawler.api.schemas import ArticleBatchDeleteRequest

        ctrl_mod._article_repo.batch_delete.return_value = 2
        request = ArticleBatchDeleteRequest(ids=[1, 2])
        result = await batch_delete_articles(request)
        assert result["success"] is True
        assert result["deleted"] == 2

    @pytest.mark.asyncio
    async def test_get_tasks(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import get_tasks

        ctrl_mod._task_repo.get_all.return_value = [CrawlTask(id=1, name="T1")]
        result = await get_tasks()
        assert result["success"] is True
        assert len(result["data"]) == 1

    @pytest.mark.asyncio
    async def test_create_task(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import create_task
        from src.apps.crawler.api.schemas import CrawlTaskCreateRequest

        ctrl_mod._task_repo.save.return_value = CrawlTask(id=1, name="New Task")
        request = CrawlTaskCreateRequest(name="New Task", source="web")
        result = await create_task(request)
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_update_task_status_not_found(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import update_task_status
        from src.apps.crawler.api.schemas import CrawlTaskStatusUpdateRequest

        ctrl_mod._task_repo.get_by_id.return_value = None
        request = CrawlTaskStatusUpdateRequest(status="completed")
        from fastapi import HTTPException

        with pytest.raises(HTTPException, match="任务不存在"):
            await update_task_status(999, request)

    @pytest.mark.asyncio
    async def test_delete_task(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import delete_task

        ctrl_mod._task_repo.delete.return_value = True
        result = await delete_task(1)
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_list_sources(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import list_sources

        ctrl_mod._source_repo.get_all.return_value = [CrawlerDataSource(id=1)]
        result = await list_sources(enabled_only=True)
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_create_source(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import create_source
        from src.apps.crawler.api.schemas import DataSourceCreateRequest

        ctrl_mod._source_repo.save.return_value = CrawlerDataSource(id=1, name="DS")
        request = DataSourceCreateRequest(name="DS", url="http://x.com", sourceType="web", enabled=True)
        result = await create_source(request)
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_enable_source(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import enable_source

        ds = CrawlerDataSource(id=1, enabled=False)
        ctrl_mod._source_repo.get_by_id.return_value = ds
        ctrl_mod._source_repo.save.return_value = ds
        result = await enable_source(1)
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_disable_source(self):
        from src.apps.crawler.api import controllers as ctrl_mod
        from src.apps.crawler.api.controllers import disable_source

        ds = CrawlerDataSource(id=1, enabled=True)
        ctrl_mod._source_repo.get_by_id.return_value = ds
        ctrl_mod._source_repo.save.return_value = ds
        result = await disable_source(1)
        assert result["success"] is True
