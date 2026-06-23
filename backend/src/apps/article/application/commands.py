"""文章管理领域 - CQRS Commands"""

from dataclasses import dataclass


@dataclass
class CreateArticleCommand:
    """创建文章命令"""

    title: str
    content: str
    summary: str = ""
    cover: str = ""
    category: str = ""
    tags: list[str] | None = None
    author: str = ""
    source: str = "原创"


@dataclass
class UpdateArticleCommand:
    """更新文章命令"""

    article_id: str
    title: str | None = None
    content: str | None = None
    summary: str | None = None
    cover: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    author: str | None = None
    source: str | None = None


@dataclass
class PublishArticleCommand:
    """发布文章命令"""

    article_id: str


@dataclass
class ArchiveArticleCommand:
    """归档文章命令"""

    article_id: str


@dataclass
class DeleteArticleCommand:
    """删除文章命令"""

    article_id: str


@dataclass
class CreateArticleVersionCommand:
    """创建文章版本命令"""

    article_id: str
    content: str
    changed_by: str
    change_description: str = ""


@dataclass
class CreateCategoryCommand:
    """创建分类命令"""

    name: str
    description: str = ""
    parent_id: int | None = None
    sort_order: int = 0


@dataclass
class UpdateCategoryCommand:
    """更新分类命令"""

    category_id: int
    name: str | None = None
    description: str | None = None
    parent_id: int | None = None
    sort_order: int | None = None
    enabled: bool | None = None


@dataclass
class DeleteCategoryCommand:
    """删除分类命令"""

    category_id: int


@dataclass
class EnableCategoryCommand:
    """启用分类命令"""

    category_id: int


@dataclass
class DisableCategoryCommand:
    """禁用分类命令"""

    category_id: int
