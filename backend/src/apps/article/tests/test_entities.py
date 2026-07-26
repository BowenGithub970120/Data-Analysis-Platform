"""文章管理领域 - 实体测试"""

import unittest

from backend.src.apps.article.domain.entities import Article, ArticleCategory, ArticleVersion


class TestArticle(unittest.TestCase):
    """文章实体测试"""

    def test_create_article(self):
        """测试创建文章"""
        article = Article(
            title="测试文章",
            content="这是测试内容",
            author="测试作者",
        )
        self.assertEqual(article.title, "测试文章")
        self.assertEqual(article.content, "这是测试内容")
        self.assertEqual(article.status, "draft")

    def test_update_content(self):
        """测试更新内容"""
        article = Article(title="测试", content="旧内容")
        article.update_content(title="新标题", content="新内容")
        self.assertEqual(article.title, "新标题")
        self.assertEqual(article.content, "新内容")

    def test_publish(self):
        """测试发布"""
        article = Article(title="测试", content="内容")
        self.assertEqual(article.status, "draft")
        self.assertIsNone(article.publish_time)

        article.publish()
        self.assertEqual(article.status, "published")
        self.assertIsNotNone(article.publish_time)

    def test_archive(self):
        """测试归档"""
        article = Article(title="测试", content="内容", status="published")
        article.archive()
        self.assertEqual(article.status, "archived")

    def test_to_dict(self):
        """测试转换为字典"""
        article = Article(
            id="test-id",
            title="测试文章",
            content="内容",
            tags=["标签1", "标签2"],
        )
        result = article.to_dict()
        self.assertEqual(result["id"], "test-id")
        self.assertEqual(result["title"], "测试文章")
        self.assertEqual(result["tags"], ["标签1", "标签2"])


class TestArticleVersion(unittest.TestCase):
    """文章版本实体测试"""

    def test_create_version(self):
        """测试创建版本"""
        version = ArticleVersion(
            article_id="test-article",
            version_number=1,
            content="版本内容",
            changed_by="user1",
        )
        self.assertEqual(version.article_id, "test-article")
        self.assertEqual(version.version_number, 1)

    def test_to_dict(self):
        """测试转换为字典"""
        version = ArticleVersion(
            article_id="test-article",
            version_number=1,
            content="内容",
        )
        result = version.to_dict()
        self.assertEqual(result["articleId"], "test-article")
        self.assertEqual(result["versionNumber"], 1)


class TestArticleCategory(unittest.TestCase):
    """文章分类实体测试"""

    def test_create_category(self):
        """测试创建分类"""
        category = ArticleCategory(
            name="测试分类",
            description="这是测试分类",
        )
        self.assertEqual(category.name, "测试分类")
        self.assertTrue(category.enabled)

    def test_enable_disable(self):
        """测试启用/禁用"""
        category = ArticleCategory(name="测试", enabled=True)
        category.disable()
        self.assertFalse(category.enabled)

        category.enable()
        self.assertTrue(category.enabled)

    def test_to_dict(self):
        """测试转换为字典"""
        category = ArticleCategory(
            id=1,
            name="测试分类",
            description="描述",
        )
        result = category.to_dict()
        self.assertEqual(result["name"], "测试分类")
        self.assertTrue(result["enabled"])


if __name__ == "__main__":
    unittest.main()
