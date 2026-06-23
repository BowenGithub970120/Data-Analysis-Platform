"""文章管理领域 - CQRS Queries"""

from dataclasses import dataclass


@dataclass
class GetArticlesQuery:
    """获取文章列表查询"""

    keyword: str = ""
    category: str = ""
    status: str = ""
    tags: list[str] | None = None
    page: int = 1
    page_size: int = 10


@dataclass
class GetArticleByIdQuery:
    """根据ID获取文章查询"""

    article_id: str


@dataclass
class SearchArticlesQuery:
    """搜索文章查询"""

    keyword: str
    page: int = 1
    page_size: int = 10


@dataclass
class GetArticleVersionsQuery:
    """获取文章版本查询"""

    article_id: str


@dataclass
class GetLatestArticleVersionQuery:
    """获取文章最新版本查询"""

    article_id: str


@dataclass
class GetCategoriesQuery:
    """获取分类列表查询"""

    enabled_only: bool = False


@dataclass
class GetCategoryByIdQuery:
    """根据ID获取分类查询"""

    category_id: int


@dataclass
class GetCategoryChildrenQuery:
    """获取子分类查询"""

    parent_id: int
