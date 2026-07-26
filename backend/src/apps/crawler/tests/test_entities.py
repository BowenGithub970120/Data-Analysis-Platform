"""Crawler 领域 - 实体测试"""

import unittest

from backend.src.apps.crawler.domain.entities import Article, CrawlTask, DataSource


class TestArticle(unittest.TestCase):
    """文章实体测试"""

    def test_create_article(self):
        """测试创建文章"""
        article = Article(
            id=1,
            title="测试文章",
            content="这是测试内容",
            source="测试来源",
            url="http://example.com",
            category="测试分类",
            product_type="测试产品",
        )
        self.assertEqual(article.id, 1)
        self.assertEqual(article.title, "测试文章")
        self.assertEqual(article.content, "这是测试内容")

    def test_article_to_dict(self):
        """测试转换为字典"""
        article = Article(
            id=1,
            title="测试文章",
            content="这是测试内容",
            source="测试来源",
            url="http://example.com",
        )
        result = article.to_dict()
        self.assertEqual(result["id"], 1)
        self.assertEqual(result["title"], "测试文章")
        self.assertIn("crawledAt", result)


class TestCrawlTask(unittest.TestCase):
    """爬取任务实体测试"""

    def test_create_task(self):
        """测试创建任务"""
        task = CrawlTask(
            id=1,
            name="测试任务",
            source="http://example.com",
        )
        self.assertEqual(task.id, 1)
        self.assertEqual(task.name, "测试任务")
        self.assertEqual(task.status, "pending")

    def test_mark_running(self):
        """测试标记为运行中"""
        task = CrawlTask(id=1, name="测试任务")
        task.mark_running()
        self.assertEqual(task.status, "running")

    def test_mark_completed(self):
        """测试标记为完成"""
        task = CrawlTask(id=1, name="测试任务")
        task.mark_completed()
        self.assertEqual(task.status, "completed")

    def test_mark_failed(self):
        """测试标记为失败"""
        task = CrawlTask(id=1, name="测试任务")
        task.mark_failed("测试错误")
        self.assertEqual(task.status, "failed")
        self.assertEqual(task.config["error"], "测试错误")

    def test_task_to_dict(self):
        """测试转换为字典"""
        task = CrawlTask(id=1, name="测试任务")
        result = task.to_dict()
        self.assertEqual(result["id"], 1)
        self.assertEqual(result["name"], "测试任务")
        self.assertIn("createdAt", result)


class TestDataSource(unittest.TestCase):
    """数据源实体测试"""

    def test_create_source(self):
        """测试创建数据源"""
        source = DataSource(
            id=1,
            name="测试来源",
            url="http://example.com",
        )
        self.assertEqual(source.id, 1)
        self.assertEqual(source.name, "测试来源")
        self.assertTrue(source.enabled)

    def test_enable_disable(self):
        """测试启用/禁用"""
        source = DataSource(id=1, name="测试来源", enabled=False)
        self.assertFalse(source.enabled)

        source.enable()
        self.assertTrue(source.enabled)

        source.disable()
        self.assertFalse(source.enabled)

    def test_update_last_crawled(self):
        """测试更新最后爬取时间"""
        source = DataSource(id=1, name="测试来源")
        self.assertIsNone(source.last_crawled)

        source.update_last_crawled()
        self.assertIsNotNone(source.last_crawled)

    def test_source_to_dict(self):
        """测试转换为字典"""
        source = DataSource(id=1, name="测试来源", url="http://example.com")
        result = source.to_dict()
        self.assertEqual(result["id"], 1)
        self.assertEqual(result["name"], "测试来源")
        self.assertTrue(result["enabled"])


if __name__ == "__main__":
    unittest.main()
