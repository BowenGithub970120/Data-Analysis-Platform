"""文章管理领域 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from .entities import Article, ArticleCategory, ArticleVersion


class ArticleRepository(ABC):
    """文章仓储接口"""

    @abstractmethod
    def get_by_id(self, article_id: str) -> Article | None:
        """根据ID获取文章"""
        raise NotImplementedError()

    @abstractmethod
    def get_all(self, criteria: Any | None = None, pagination: Any | None = None) -> tuple[list[Article], int]:
        """获取文章列表"""
        raise NotImplementedError()

    @abstractmethod
    def save(self, article: Article) -> Article:
        """保存文章"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, article_id: str) -> bool:
        """删除文章"""
        raise NotImplementedError()

    @abstractmethod
    def search(self, keyword: str, pagination: Any | None = None) -> tuple[list[Article], int]:
        """搜索文章"""
        raise NotImplementedError()


class ArticleVersionRepository(ABC):
    """文章版本仓储接口"""

    @abstractmethod
    def get_by_id(self, version_id: int) -> ArticleVersion | None:
        """根据ID获取版本"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_article_id(self, article_id: str) -> list[ArticleVersion]:
        """根据文章ID获取所有版本"""
        raise NotImplementedError()

    @abstractmethod
    def get_latest_version(self, article_id: str) -> ArticleVersion | None:
        """获取文章最新版本"""
        raise NotImplementedError()

    @abstractmethod
    def save(self, version: ArticleVersion) -> ArticleVersion:
        """保存版本"""
        raise NotImplementedError()

    @abstractmethod
    def delete_by_article_id(self, article_id: str) -> int:
        """删除文章的所有版本"""
        raise NotImplementedError()


class ArticleCategoryRepository(ABC):
    """文章分类仓储接口"""

    @abstractmethod
    def get_by_id(self, category_id: int) -> ArticleCategory | None:
        """根据ID获取分类"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_name(self, name: str) -> ArticleCategory | None:
        """根据名称获取分类"""
        raise NotImplementedError()

    @abstractmethod
    def get_all(self, enabled_only: bool = False) -> list[ArticleCategory]:
        """获取所有分类"""
        raise NotImplementedError()

    @abstractmethod
    def get_children(self, parent_id: int) -> list[ArticleCategory]:
        """获取子分类"""
        raise NotImplementedError()

    @abstractmethod
    def save(self, category: ArticleCategory) -> ArticleCategory:
        """保存分类"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, category_id: int) -> bool:
        """删除分类"""
        raise NotImplementedError()
