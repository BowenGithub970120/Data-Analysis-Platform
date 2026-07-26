"""Crawler 领域 - 服务测试"""

import unittest
from datetime import datetime

from backend.src.apps.crawler.domain.entities import Article, CrawlTask, DataSource
from backend.src.apps.crawler.domain.services import ArticleFilterService, CrawlTaskService, DataSourceService
from backend.src.apps.crawler.domain.value_objects import FilterCriteria


class TestArticleFilterService(unittest.TestCase):
    """文章过滤服务测试"""

    def test_filter_articles_by_keyword(self):
        """测试根据关键词过滤文章"""
        articles = [
            Article(id=1, title="Python 教程", content="Python 是一门编程语言"),
            Article(id=2, title="Java 教程", content="Java 是一门编程语言"),
            Article(id=3, title="测试文档", content="这是测试内容"),
        ]

        criteria = FilterCriteria(keywords=["Python"])
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].id, 1)

    def test_deduplicate_articles(self):
        """测试去重文章"""
        articles = [
            Article(id=1, title="文章1", url="http://example.com/1"),
            Article(id=2, title="文章2", url="http://example.com/2"),
            Article(id=3, title="文章3", url="http://example.com/1"),  # 重复URL
        ]

        unique = ArticleFilterService.deduplicate_articles(articles)
        self.assertEqual(len(unique), 2)

    def test_filter_by_date_range(self):
        """测试根据日期范围过滤"""
        articles = [
            Article(id=1, title="文章1", publish_time=datetime(2024, 1, 1)),
            Article(id=2, title="文章2", publish_time=datetime(2024, 6, 15)),
            Article(id=3, title="文章3", publish_time=datetime(2024, 12, 31)),
        ]

        criteria = FilterCriteria(
            date_from=datetime(2024, 6, 1),
            date_to=datetime(2024, 6, 30),
        )
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].id, 2)

    def test_filter_by_category(self):
        """测试根据分类过滤"""
        articles = [
            Article(id=1, title="文章1", category="技术"),
            Article(id=2, title="文章2", category="生活"),
            Article(id=3, title="文章3", category="技术"),
        ]

        criteria = FilterCriteria(categories=["技术"])
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 2)

    def test_filter_by_min_length(self):
        """测试根据最小长度过滤"""
        articles = [
            Article(id=1, title="文章1", content="短"),
            Article(id=2, title="文章2", content="这是一篇长文章"),
        ]

        criteria = FilterCriteria(min_length=5)
        filtered = ArticleFilterService.filter_articles(articles, criteria)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].id, 2)


class TestCrawlTaskService(unittest.TestCase):
    """爬取任务服务测试"""

    def test_validate_valid_task(self):
        """测试验证有效任务"""
        task = CrawlTask(name="测试任务", source="http://example.com")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertTrue(valid)
        self.assertEqual(error, "")

    def test_validate_task_without_name(self):
        """测试验证无名称任务"""
        task = CrawlTask(name="", source="http://example.com")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertFalse(valid)
        self.assertIn("名称", error)

    def test_validate_task_without_source(self):
        """测试验证无来源任务"""
        task = CrawlTask(name="测试任务", source="")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertFalse(valid)
        self.assertIn("数据源", error)

    def test_validate_task_with_invalid_status(self):
        """测试验证无效状态"""
        task = CrawlTask(name="测试任务", source="http://example.com", status="invalid")
        valid, error = CrawlTaskService.validate_task(task)
        self.assertFalse(valid)
        self.assertIn("状态", error)

    def test_can_start_pending_task(self):
        """测试可以开始待处理任务"""
        task = CrawlTask(name="测试任务", source="http://example.com", status="pending")
        can_start, reason = CrawlTaskService.can_start(task)
        self.assertTrue(can_start)

    def test_cannot_start_running_task(self):
        """测试无法开始运行中任务"""
        task = CrawlTask(name="测试任务", source="http://example.com", status="running")
        can_start, reason = CrawlTaskService.can_start(task)
        self.assertFalse(can_start)
        self.assertIn("正在运行", reason)


class TestDataSourceService(unittest.TestCase):
    """数据源服务测试"""

    def test_validate_valid_source(self):
        """测试验证有效数据源"""
        source = DataSource(name="测试来源", url="http://example.com")
        valid, error = DataSourceService.validate_source(source)
        self.assertTrue(valid)

    def test_validate_source_without_name(self):
        """测试验证无名称数据源"""
        source = DataSource(name="", url="http://example.com")
        valid, error = DataSourceService.validate_source(source)
        self.assertFalse(valid)
        self.assertIn("名称", error)

    def test_validate_source_without_url(self):
        """测试验证无URL数据源"""
        source = DataSource(name="测试来源", url="")
        valid, error = DataSourceService.validate_source(source)
        self.assertFalse(valid)
        self.assertIn("URL", error)

    def test_validate_source_with_invalid_type(self):
        """测试验证无效类型数据源"""
        source = DataSource(name="测试来源", url="http://example.com", source_type="invalid")
        valid, error = DataSourceService.validate_source(source)
        self.assertFalse(valid)
        self.assertIn("类型", error)

    def test_is_enabled(self):
        """测试是否启用"""
        source = DataSource(name="测试来源", url="http://example.com", enabled=True)
        self.assertTrue(DataSourceService.is_enabled(source))

        source.enabled = False
        self.assertFalse(DataSourceService.is_enabled(source))


if __name__ == "__main__":
    unittest.main()
