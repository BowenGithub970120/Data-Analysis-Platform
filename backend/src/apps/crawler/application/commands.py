"""爬虫领域 - CQRS Commands"""

from dataclasses import dataclass
from typing import Any


@dataclass
class CreateArticleCommand:
    """创建文章命令"""

    title: str
    content: str
    source: str
    url: str
    publish_time: str | None = None
    category: str = ""
    product_type: str = ""
    metadata: dict[str, Any] | None = None


@dataclass
class UpdateArticleCommand:
    """更新文章命令"""

    article_id: int
    title: str | None = None
    content: str | None = None
    source: str | None = None
    url: str | None = None
    publish_time: str | None = None
    category: str | None = None
    product_type: str | None = None
    metadata: dict[str, Any] | None = None


@dataclass
class DeleteArticleCommand:
    """删除文章命令"""

    article_id: int


@dataclass
class BatchDeleteArticlesCommand:
    """批量删除文章命令"""

    article_ids: list[int]


@dataclass
class CreateCrawlTaskCommand:
    """创建爬取任务命令"""

    name: str
    source: str
    config: dict[str, Any] | None = None


@dataclass
class UpdateCrawlTaskStatusCommand:
    """更新任务状态命令"""

    task_id: int
    status: str
    error: str | None = None


@dataclass
class DeleteCrawlTaskCommand:
    """删除任务命令"""

    task_id: int


@dataclass
class CreateDataSourceCommand:
    """创建数据源命令"""

    name: str
    url: str
    source_type: str = "web"
    enabled: bool = True


@dataclass
class UpdateDataSourceCommand:
    """更新数据源命令"""

    source_id: int
    name: str | None = None
    url: str | None = None
    source_type: str | None = None
    enabled: bool | None = None


@dataclass
class DeleteDataSourceCommand:
    """删除数据源命令"""

    source_id: int


@dataclass
class EnableDataSourceCommand:
    """启用数据源命令"""

    source_id: int


@dataclass
class DisableDataSourceCommand:
    """禁用数据源命令"""

    source_id: int
