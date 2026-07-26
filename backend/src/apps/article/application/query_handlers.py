"""文章管理领域 - 查询处理器"""

from typing import Any

from ..domain.repositories import ArticleCategoryRepository, ArticleRepository, ArticleVersionRepository
from .queries import (
    GetArticleByIdQuery,
    GetArticlesQuery,
    GetArticleVersionsQuery,
    GetCategoriesQuery,
    GetCategoryByIdQuery,
    GetCategoryChildrenQuery,
    GetLatestArticleVersionQuery,
    SearchArticlesQuery,
)


class ArticleQueryHandler:
    """文章查询处理器"""

    def __init__(self, article_repo: ArticleRepository):
        self._article_repo = article_repo

    def handle_get_articles(self, query: GetArticlesQuery) -> dict[str, Any]:
        """处理获取文章列表查询"""
        # 构建查询条件
        criteria = {
            "keyword": query.keyword,
            "category": query.category,
            "status": query.status,
            "tags": query.tags,
        }

        pagination = {
            "page": query.page,
            "page_size": query.page_size,
        }

        articles, total = self._article_repo.get_all(
            criteria=criteria,
            pagination=pagination,
        )

        return {
            "success": True,
            "code": 200,
            "message": "获取成功",
            "data": [article.to_dict() for article in articles],
            "total": total,
            "page": query.page,
            "pageSize": query.page_size,
        }

    def handle_get_by_id(self, query: GetArticleByIdQuery) -> dict[str, Any]:
        """处理根据ID获取文章查询"""
        article = self._article_repo.get_by_id(query.article_id)
        if not article:
            return {"success": False, "code": 400, "message": "文章不存在", "error": "文章不存在"}

        return {
            "success": True,
            "code": 200,
            "message": "获取成功",
            "data": article.to_dict(),
        }

    def handle_search(self, query: SearchArticlesQuery) -> dict[str, Any]:
        """处理搜索文章查询"""
        articles, total = self._article_repo.search(
            keyword=query.keyword,
            pagination={
                "page": query.page,
                "page_size": query.page_size,
            },
        )

        return {
            "success": True,
            "code": 200,
            "message": "搜索成功",
            "data": [article.to_dict() for article in articles],
            "total": total,
            "page": query.page,
            "pageSize": query.page_size,
        }


class ArticleVersionQueryHandler:
    """文章版本查询处理器"""

    def __init__(self, version_repo: ArticleVersionRepository):
        self._version_repo = version_repo

    def handle_get_versions(self, query: GetArticleVersionsQuery) -> dict[str, Any]:
        """处理获取文章版本查询"""
        versions = self._version_repo.get_by_article_id(query.article_id)
        return {
            "success": True,
            "code": 200,
            "message": "获取成功",
            "data": [version.to_dict() for version in versions],
        }

    def handle_get_latest_version(self, query: GetLatestArticleVersionQuery) -> dict[str, Any]:
        """处理获取文章最新版本查询"""
        version = self._version_repo.get_latest_version(query.article_id)
        if not version:
            return {"success": False, "code": 400, "message": "版本不存在", "error": "版本不存在"}

        return {
            "success": True,
            "code": 200,
            "message": "获取成功",
            "data": version.to_dict(),
        }


class CategoryQueryHandler:
    """分类查询处理器"""

    def __init__(self, category_repo: ArticleCategoryRepository):
        self._category_repo = category_repo

    def handle_get_categories(self, query: GetCategoriesQuery) -> dict[str, Any]:
        """处理获取分类列表查询"""
        categories = self._category_repo.get_all(enabled_only=query.enabled_only)
        return {
            "success": True,
            "code": 200,
            "message": "获取成功",
            "data": [category.to_dict() for category in categories],
        }

    def handle_get_by_id(self, query: GetCategoryByIdQuery) -> dict[str, Any]:
        """处理根据ID获取分类查询"""
        category = self._category_repo.get_by_id(query.category_id)
        if not category:
            return {"success": False, "code": 400, "message": "分类不存在", "error": "分类不存在"}

        return {
            "success": True,
            "code": 200,
            "message": "获取成功",
            "data": category.to_dict(),
        }

    def handle_get_children(self, query: GetCategoryChildrenQuery) -> dict[str, Any]:
        """处理获取子分类查询"""
        children = self._category_repo.get_children(query.parent_id)
        return {
            "success": True,
            "code": 200,
            "message": "获取成功",
            "data": [category.to_dict() for category in children],
        }
