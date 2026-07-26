"""文章管理领域 - 服务测试"""

import unittest

from backend.src.apps.article.domain.entities import Article, ArticleCategory
from backend.src.apps.article.domain.services import ArticleCategoryService, ArticleService


class TestArticleService(unittest.TestCase):
    """文章服务测试"""

    def test_validate_valid_article(self):
        """测试验证有效文章"""
        article = Article(title="测试", content="内容")
        valid, error = ArticleService.validate_article(article)
        self.assertTrue(valid)

    def test_validate_article_without_title(self):
        """测试验证无标题文章"""
        article = Article(title="", content="内容")
        valid, error = ArticleService.validate_article(article)
        self.assertFalse(valid)
        self.assertIn("标题", error)

    def test_validate_article_without_content(self):
        """测试验证无内容文章"""
        article = Article(title="测试", content="")
        valid, error = ArticleService.validate_article(article)
        self.assertFalse(valid)
        self.assertIn("内容", error)

    def test_validate_article_invalid_status(self):
        """测试验证无效状态"""
        article = Article(title="测试", content="内容", status="invalid")
        valid, error = ArticleService.validate_article(article)
        self.assertFalse(valid)
        self.assertIn("状态", error)

    def test_can_publish(self):
        """测试可以发布"""
        article = Article(title="测试", content="内容", status="draft")
        can_publish, reason = ArticleService.can_publish(article)
        self.assertTrue(can_publish)

    def test_cannot_publish_already_published(self):
        """测试不能发布已发布的文章"""
        article = Article(title="测试", content="内容", status="published")
        can_publish, reason = ArticleService.can_publish(article)
        self.assertFalse(can_publish)
        self.assertIn("已发布", reason)

    def test_generate_summary(self):
        """测试生成摘要"""
        content = "这是测试内容" * 50
        summary = ArticleService.generate_summary(content, max_length=10)
        self.assertEqual(len(summary), 13)  # 10 + "..."

    def test_calculate_read_time(self):
        """测试计算阅读时间"""
        content = "测试内容" * 500  # 约2000字
        read_time = ArticleService.calculate_read_time(content)
        self.assertGreaterEqual(read_time, 1)


class TestArticleCategoryService(unittest.TestCase):
    """分类服务测试"""

    def test_validate_valid_category(self):
        """测试验证有效分类"""
        category = ArticleCategory(name="测试分类")
        valid, error = ArticleCategoryService.validate_category(category)
        self.assertTrue(valid)

    def test_validate_category_without_name(self):
        """测试验证无名称分类"""
        category = ArticleCategory(name="")
        valid, error = ArticleCategoryService.validate_category(category)
        self.assertFalse(valid)
        self.assertIn("名称", error)

    def test_can_delete(self):
        """测试可以删除"""
        category = ArticleCategory(name="测试", enabled=True)
        can_delete, reason = ArticleCategoryService.can_delete(category)
        self.assertTrue(can_delete)

    def test_cannot_delete_disabled(self):
        """测试不能删除禁用的分类"""
        category = ArticleCategory(name="测试", enabled=False)
        can_delete, reason = ArticleCategoryService.can_delete(category)
        self.assertFalse(can_delete)

    def test_get_subcategories(self):
        """测试获取子分类"""
        all_categories = [
            ArticleCategory(id=1, name="分类1"),
            ArticleCategory(id=2, name="子分类1", parent_id=1),
            ArticleCategory(id=3, name="子分类2", parent_id=1),
            ArticleCategory(id=4, name="分类2"),
        ]

        children = ArticleCategoryService.get_subcategories(1, all_categories)
        self.assertEqual(len(children), 2)
        self.assertEqual(children[0].name, "子分类1")


if __name__ == "__main__":
    unittest.main()
