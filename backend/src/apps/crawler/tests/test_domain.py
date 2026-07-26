"""crawler 领域层单元测试。

测试 domain/entities.py、domain/services.py、domain/value_objects.py。
所有测试均为纯单元测试，不依赖数据库或网络。
"""

from __future__ import annotations

from datetime import datetime

import pytest

from backend.src.apps.crawler.domain.entities import Article, CrawlTask, DataSource
from backend.src.apps.crawler.domain.services import (
    ArticleFilterService,
    CrawlTaskService,
    DataSourceService,
)
from backend.src.apps.crawler.domain.value_objects import (
    CrawlConfig,
    CrawlResult,
    FilterCriteria,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Article 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestArticle:
    """Article 实体测试。"""

    def test_create_default(self) -> None:
        """创建默认文章实体。"""
        article = Article()
        assert article.id is None
        assert article.title == ""
        assert article.content == ""
        assert article.source == ""
        assert article.url == ""
        assert article.publish_time is None
        assert article.category == ""
        assert article.product_type == ""
        assert article.metadata == {}
        assert isinstance(article.crawled_at, datetime)

    def test_create_with_all_fields(self) -> None:
        """创建带全部字段的文章。"""
        now = datetime(2026, 1, 15, 10, 30, 0)
        publish = datetime(2026, 1, 10, 8, 0, 0)
        article = Article(
            id=1,
            title="牛肉价格分析",
            content="今日牛肉价格上涨...",
            source="必孚",
            url="https://example.com/article/1",
            publish_time=publish,
            category="市场分析",
            product_type="牛肉",
            crawled_at=now,
            metadata={"author": "分析师"},
        )
        assert article.id == 1
        assert article.title == "牛肉价格分析"
        assert article.source == "必孚"
        assert article.publish_time == publish
        assert article.metadata == {"author": "分析师"}

    def test_to_dict(self) -> None:
        """to_dict() 返回正确的字典。"""
        publish = datetime(2026, 1, 10, 8, 0, 0)
        article = Article(
            id=42,
            title="测试标题",
            content="测试内容",
            source="测试来源",
            url="https://example.com/test",
            publish_time=publish,
            category="新闻",
            product_type="猪肉",
            metadata={"key": "value"},
        )
        result = article.to_dict()
        assert result["id"] == 42
        assert result["title"] == "测试标题"
        assert result["content"] == "测试内容"
        assert result["source"] == "测试来源"
        assert result["url"] == "https://example.com/test"
        assert result["publishTime"] == publish.isoformat()
        assert result["category"] == "新闻"
        assert result["productType"] == "猪肉"
        assert result["metadata"] == {"key": "value"}
        assert "crawledAt" in result

    def test_to_dict_publish_time_none(self) -> None:
        """publish_time 为 None 时 to_dict() 返回 None。"""
        article = Article(title="无日期文章")
        result = article.to_dict()
        assert result["publishTime"] is None

    def test_metadata_default_is_independent(self) -> None:
        """每个实体的 metadata 默认值应独立。"""
        a1 = Article()
        a2 = Article()
        a1.metadata["key"] = "value"
        assert "key" not in a2.metadata


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlTask 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlTask:
    """CrawlTask 实体测试。"""

    def test_create_default(self) -> None:
        """创建默认任务实体。"""
        task = CrawlTask()
        assert task.id is None
        assert task.name == ""
        assert task.source == ""
        assert task.status == "pending"
        assert task.config == {}
        assert isinstance(task.created_at, datetime)
        assert isinstance(task.updated_at, datetime)

    def test_create_with_fields(self) -> None:
        """创建带字段的任务。"""
        task = CrawlTask(
            id=1,
            name="每日爬取",
            source="必孚",
            status="running",
            config={"interval": 3600},
        )
        assert task.id == 1
        assert task.name == "每日爬取"
        assert task.source == "必孚"
        assert task.status == "running"
        assert task.config == {"interval": 3600}

    def test_mark_running(self) -> None:
        """mark_running() 将状态设为 running。"""
        task = CrawlTask(name="test", source="src")
        old_updated = task.updated_at
        task.mark_running()
        assert task.status == "running"
        assert task.updated_at >= old_updated

    def test_mark_completed(self) -> None:
        """mark_completed() 将状态设为 completed。"""
        task = CrawlTask(name="test", source="src")
        task.mark_completed()
        assert task.status == "completed"

    def test_mark_failed(self) -> None:
        """mark_failed() 将状态设为 failed 并记录错误。"""
        task = CrawlTask(name="test", source="src")
        task.mark_failed("连接超时")
        assert task.status == "failed"
        assert task.config["error"] == "连接超时"

    def test_to_dict(self) -> None:
        """to_dict() 返回正确的字典。"""
        task = CrawlTask(
            id=5,
            name="任务A",
            source="来源A",
            status="completed",
            config={"key": "val"},
        )
        result = task.to_dict()
        assert result["id"] == 5
        assert result["name"] == "任务A"
        assert result["source"] == "来源A"
        assert result["status"] == "completed"
        assert result["config"] == {"key": "val"}
        assert "createdAt" in result
        assert "updatedAt" in result

    def test_config_default_is_independent(self) -> None:
        """每个任务的 config 默认值应独立。"""
        t1 = CrawlTask()
        t2 = CrawlTask()
        t1.config["key"] = "val"
        assert "key" not in t2.config


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSource 实体
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSource:
    """DataSource 实体测试。"""

    def test_create_default(self) -> None:
        """创建默认数据源。"""
        ds = DataSource()
        assert ds.id is None
        assert ds.name == ""
        assert ds.url == ""
        assert ds.source_type == "web"
        assert ds.enabled is True
        assert ds.last_crawled is None

    def test_create_with_fields(self) -> None:
        """创建带字段的数据源。"""
        ds = DataSource(
            id=1,
            name="必孚数据",
            url="https://beefchina.com",
            source_type="api",
            enabled=False,
        )
        assert ds.id == 1
        assert ds.name == "必孚数据"
        assert ds.url == "https://beefchina.com"
        assert ds.source_type == "api"
        assert ds.enabled is False

    def test_enable(self) -> None:
        """enable() 启用数据源。"""
        ds = DataSource(enabled=False)
        assert ds.enabled is False
        ds.enable()
        assert ds.enabled is True

    def test_disable(self) -> None:
        """disable() 禁用数据源。"""
        ds = DataSource(enabled=True)
        assert ds.enabled is True
        ds.disable()
        assert ds.enabled is False

    def test_update_last_crawled(self) -> None:
        """update_last_crawled() 设置最后爬取时间。"""
        ds = DataSource()
        assert ds.last_crawled is None
        ds.update_last_crawled()
        assert ds.last_crawled is not None
        assert isinstance(ds.last_crawled, datetime)

    def test_to_dict(self) -> None:
        """to_dict() 返回正确的字典。"""
        now = datetime(2026, 1, 15, 12, 0, 0)
        ds = DataSource(
            id=3,
            name="数据源",
            url="https://example.com",
            source_type="rss",
            enabled=True,
            last_crawled=now,
        )
        result = ds.to_dict()
        assert result["id"] == 3
        assert result["name"] == "数据源"
        assert result["url"] == "https://example.com"
        assert result["sourceType"] == "rss"
        assert result["enabled"] is True
        assert result["lastCrawled"] == now.isoformat()

    def test_to_dict_last_crawled_none(self) -> None:
        """last_crawled 为 None 时 to_dict() 返回 None。"""
        ds = DataSource(name="test")
        result = ds.to_dict()
        assert result["lastCrawled"] is None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ArticleFilterService
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestArticleFilterService:
    """ArticleFilterService 测试。"""

    def test_filter_articles_by_keyword(self) -> None:
        """按关键词过滤文章。"""
        articles = [
            Article(title="牛肉价格分析", content="今日牛肉上涨"),
            Article(title="猪肉市场", content="猪肉供应充足"),
            Article(title="羊肉需求", content="牛肉和羊肉均涨价"),
        ]
        criteria = FilterCriteria(keywords=["牛肉"])
        result = ArticleFilterService.filter_articles(articles, criteria)
        assert len(result) == 2
        assert result[0].title == "牛肉价格分析"
        assert result[1].title == "羊肉需求"

    def test_filter_articles_by_category(self) -> None:
        """按分类过滤文章。"""
        articles = [
            Article(title="A", category="市场"),
            Article(title="B", category="新闻"),
            Article(title="C", category="市场"),
        ]
        criteria = FilterCriteria(categories=["市场"])
        result = ArticleFilterService.filter_articles(articles, criteria)
        assert len(result) == 2

    def test_filter_articles_by_date_range(self) -> None:
        """按日期范围过滤文章。"""
        articles = [
            Article(title="A", publish_time=datetime(2026, 1, 1), content="x" * 10),
            Article(title="B", publish_time=datetime(2026, 6, 1), content="x" * 10),
            Article(title="C", publish_time=datetime(2026, 12, 1), content="x" * 10),
        ]
        criteria = FilterCriteria(
            date_from=datetime(2026, 3, 1),
            date_to=datetime(2026, 9, 1),
        )
        result = ArticleFilterService.filter_articles(articles, criteria)
        assert len(result) == 1
        assert result[0].title == "B"

    def test_filter_articles_by_min_length(self) -> None:
        """按最小内容长度过滤。"""
        articles = [
            Article(title="A", content="短"),
            Article(title="B", content="这是一段较长的内容"),
        ]
        criteria = FilterCriteria(min_length=5)
        result = ArticleFilterService.filter_articles(articles, criteria)
        assert len(result) == 1
        assert result[0].title == "B"

    def test_filter_articles_no_criteria(self) -> None:
        """无过滤条件返回全部。"""
        articles = [
            Article(title="A", content="x"),
            Article(title="B", content="y"),
        ]
        criteria = FilterCriteria()
        result = ArticleFilterService.filter_articles(articles, criteria)
        assert len(result) == 2

    def test_deduplicate_articles(self) -> None:
        """按 URL 去重文章。"""
        articles = [
            Article(title="A", url="https://example.com/1"),
            Article(title="A副本", url="https://example.com/1"),
            Article(title="B", url="https://example.com/2"),
            Article(title="C", url=""),
        ]
        result = ArticleFilterService.deduplicate_articles(articles)
        # 空 URL 的文章被跳过（falsy），去重后剩 2 条
        assert len(result) == 2
        urls = [a.url for a in result]
        assert "https://example.com/1" in urls
        assert "https://example.com/2" in urls

    def test_deduplicate_articles_empty(self) -> None:
        """空列表去重返回空列表。"""
        result = ArticleFilterService.deduplicate_articles([])
        assert result == []


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlTaskService
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlTaskService:
    """CrawlTaskService 测试。"""

    def test_validate_task_valid(self) -> None:
        """验证有效任务。"""
        task = CrawlTask(name="任务", source="来源", status="pending")
        valid, error = CrawlTaskService.validate_task(task)
        assert valid is True
        assert error == ""

    def test_validate_task_empty_name(self) -> None:
        """任务名称为空时验证失败。"""
        task = CrawlTask(name="", source="来源")
        valid, error = CrawlTaskService.validate_task(task)
        assert valid is False
        assert "名称" in error

    def test_validate_task_empty_source(self) -> None:
        """数据源为空时验证失败。"""
        task = CrawlTask(name="任务", source="")
        valid, error = CrawlTaskService.validate_task(task)
        assert valid is False
        assert "数据源" in error

    def test_validate_task_invalid_status(self) -> None:
        """无效状态验证失败。"""
        task = CrawlTask(name="任务", source="来源", status="invalid")
        valid, error = CrawlTaskService.validate_task(task)
        assert valid is False
        assert "状态" in error

    def test_can_start_pending(self) -> None:
        """pending 状态可以开始。"""
        task = CrawlTask(status="pending")
        can_start, reason = CrawlTaskService.can_start(task)
        assert can_start is True

    def test_can_start_running(self) -> None:
        """running 状态不能开始。"""
        task = CrawlTask(status="running")
        can_start, reason = CrawlTaskService.can_start(task)
        assert can_start is False
        assert "运行中" in reason

    def test_can_start_completed(self) -> None:
        """completed 状态不能开始。"""
        task = CrawlTask(status="completed")
        can_start, reason = CrawlTaskService.can_start(task)
        assert can_start is False
        assert "已完成" in reason

    def test_can_start_failed(self) -> None:
        """failed 状态可以重新开始。"""
        task = CrawlTask(status="failed")
        can_start, _ = CrawlTaskService.can_start(task)
        assert can_start is True


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataSourceService
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataSourceService:
    """DataSourceService 测试。"""

    def test_validate_source_valid(self) -> None:
        """验证有效数据源。"""
        ds = DataSource(name="数据源", url="https://example.com", source_type="web")
        valid, error = DataSourceService.validate_source(ds)
        assert valid is True
        assert error == ""

    def test_validate_source_empty_name(self) -> None:
        """名称为空时验证失败。"""
        ds = DataSource(name="", url="https://example.com")
        valid, error = DataSourceService.validate_source(ds)
        assert valid is False
        assert "名称" in error

    def test_validate_source_empty_url(self) -> None:
        """URL 为空时验证失败。"""
        ds = DataSource(name="数据源", url="")
        valid, error = DataSourceService.validate_source(ds)
        assert valid is False
        assert "URL" in error

    def test_validate_source_invalid_type(self) -> None:
        """无效类型验证失败。"""
        ds = DataSource(name="数据源", url="https://example.com", source_type="invalid")
        valid, error = DataSourceService.validate_source(ds)
        assert valid is False
        assert "类型" in error

    def test_validate_source_api_type(self) -> None:
        """api 类型验证通过。"""
        ds = DataSource(name="数据源", url="https://example.com", source_type="api")
        valid, _ = DataSourceService.validate_source(ds)
        assert valid is True

    def test_validate_source_rss_type(self) -> None:
        """rss 类型验证通过。"""
        ds = DataSource(name="数据源", url="https://example.com", source_type="rss")
        valid, _ = DataSourceService.validate_source(ds)
        assert valid is True

    def test_is_enabled_true(self) -> None:
        """已启用的数据源返回 True。"""
        ds = DataSource(enabled=True)
        assert DataSourceService.is_enabled(ds) is True

    def test_is_enabled_false(self) -> None:
        """已禁用的数据源返回 False。"""
        ds = DataSource(enabled=False)
        assert DataSourceService.is_enabled(ds) is False


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlConfig 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlConfig:
    """CrawlConfig 值对象测试。"""

    def test_create_default(self) -> None:
        """创建默认配置。"""
        config = CrawlConfig()
        assert config.timeout == 30
        assert config.retry_count == 3
        assert config.proxy_enabled is False
        assert config.user_agent == "Mozilla/5.0"
        assert config.headers == {}

    def test_create_with_fields(self) -> None:
        """创建带字段的配置。"""
        config = CrawlConfig(
            timeout=60,
            retry_count=5,
            proxy_enabled=True,
            user_agent="CustomBot/1.0",
            headers={"Accept": "application/json"},
        )
        assert config.timeout == 60
        assert config.retry_count == 5
        assert config.proxy_enabled is True
        assert config.user_agent == "CustomBot/1.0"
        assert config.headers == {"Accept": "application/json"}

    def test_to_dict(self) -> None:
        """to_dict() 返回正确字典。"""
        config = CrawlConfig(timeout=45, retry_count=2)
        result = config.to_dict()
        assert result["timeout"] == 45
        assert result["retryCount"] == 2
        assert result["proxyEnabled"] is False
        assert result["userAgent"] == "Mozilla/5.0"
        assert result["headers"] == {}

    def test_is_frozen(self) -> None:
        """CrawlConfig 是不可变的。"""
        config = CrawlConfig()
        with pytest.raises(AttributeError):
            config.timeout = 100  # type: ignore[misc]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FilterCriteria 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFilterCriteria:
    """FilterCriteria 值对象测试。"""

    def test_create_default(self) -> None:
        """创建默认过滤条件。"""
        criteria = FilterCriteria()
        assert criteria.keywords == []
        assert criteria.date_from is None
        assert criteria.date_to is None
        assert criteria.categories == []
        assert criteria.min_length == 0

    def test_create_with_fields(self) -> None:
        """创建带字段的过滤条件。"""
        criteria = FilterCriteria(
            keywords=["牛肉", "价格"],
            categories=["市场"],
            min_length=10,
        )
        assert criteria.keywords == ["牛肉", "价格"]
        assert criteria.categories == ["市场"]
        assert criteria.min_length == 10

    def test_matches_keyword(self) -> None:
        """关键词匹配。"""
        criteria = FilterCriteria(keywords=["牛肉"])
        article = Article(title="牛肉价格", content="内容")
        assert criteria.matches(article) is True

    def test_matches_no_keyword(self) -> None:
        """关键词不匹配。"""
        criteria = FilterCriteria(keywords=["猪肉"])
        article = Article(title="牛肉价格", content="内容")
        assert criteria.matches(article) is False

    def test_matches_category(self) -> None:
        """分类匹配。"""
        criteria = FilterCriteria(categories=["市场"])
        article = Article(title="A", content="x", category="市场")
        assert criteria.matches(article) is True

    def test_matches_category_not_in_list(self) -> None:
        """分类不在列表中。"""
        criteria = FilterCriteria(categories=["新闻"])
        article = Article(title="A", content="x", category="市场")
        assert criteria.matches(article) is False

    def test_matches_min_length(self) -> None:
        """最小长度匹配。"""
        criteria = FilterCriteria(min_length=5)
        article = Article(title="A", content="短文本")
        assert criteria.matches(article) is False

    def test_matches_date_range(self) -> None:
        """日期范围匹配。"""
        criteria = FilterCriteria(
            date_from=datetime(2026, 1, 1),
            date_to=datetime(2026, 12, 31),
        )
        article = Article(title="A", content="x" * 10, publish_time=datetime(2026, 6, 1))
        assert criteria.matches(article) is True

    def test_matches_date_out_of_range(self) -> None:
        """日期超出范围不匹配。"""
        criteria = FilterCriteria(
            date_from=datetime(2026, 1, 1),
            date_to=datetime(2026, 6, 30),
        )
        article = Article(title="A", content="x" * 10, publish_time=datetime(2026, 12, 1))
        assert criteria.matches(article) is False

    def test_to_dict(self) -> None:
        """to_dict() 返回正确字典。"""
        criteria = FilterCriteria(
            keywords=["牛肉"],
            date_from=datetime(2026, 1, 1),
            min_length=5,
        )
        result = criteria.to_dict()
        assert result["keywords"] == ["牛肉"]
        assert result["dateFrom"] == datetime(2026, 1, 1).isoformat()
        assert result["dateTo"] is None
        assert result["minLength"] == 5

    def test_is_frozen(self) -> None:
        """FilterCriteria 是不可变的。"""
        criteria = FilterCriteria()
        with pytest.raises(AttributeError):
            criteria.min_length = 100  # type: ignore[misc]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CrawlResult 值对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCrawlResult:
    """CrawlResult 值对象测试。"""

    def test_create_default(self) -> None:
        """创建默认爬取结果。"""
        result = CrawlResult()
        assert result.success is True
        assert result.article_count == 0
        assert result.error_message == ""
        assert result.duration == 0.0
        assert result.timestamp is not None

    def test_create_with_fields(self) -> None:
        """创建带字段的爬取结果。"""
        result = CrawlResult(
            success=False,
            article_count=50,
            error_message="连接超时",
            duration=12.5,
        )
        assert result.success is False
        assert result.article_count == 50
        assert result.error_message == "连接超时"
        assert result.duration == 12.5

    def test_to_dict(self) -> None:
        """to_dict() 返回正确字典。"""
        result = CrawlResult(success=True, article_count=100, duration=5.0)
        d = result.to_dict()
        assert d["success"] is True
        assert d["articleCount"] == 100
        assert d["errorMessage"] == ""
        assert d["duration"] == 5.0
        assert "timestamp" in d

    def test_is_frozen(self) -> None:
        """CrawlResult 是不可变的。"""
        result = CrawlResult()
        with pytest.raises(AttributeError):
            result.success = False  # type: ignore[misc]
