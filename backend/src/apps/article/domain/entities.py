"""文章管理领域 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Article:
    """文章聚合根

    代表一篇文章。

    Attributes:
        id: 文章ID
        title: 标题
        content: 内容
        summary: 摘要
        cover: 封面图
        category: 分类
        tags: 标签列表
        status: 状态 (draft/published/archived)
        author: 作者
        source: 来源 (原创/转载)
        created_at: 创建时间
        updated_at: 更新时间
        publish_time: 发布时间
    """

    id: str = ""  # UUID
    title: str = ""
    content: str = ""
    summary: str = ""
    cover: str = ""
    category: str = ""
    tags: list[str] = field(default_factory=list)
    status: str = "draft"
    author: str = ""
    source: str = "原创"
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    publish_time: datetime | None = None

    def update_content(
        self,
        title: str = "",
        content: str = "",
        summary: str = "",
        cover: str = "",
        category: str = "",
        tags: list[str] | None = None,
        author: str = "",
        source: str = "",
    ) -> None:
        """更新文章内容"""
        if title:
            self.title = title
        if content:
            self.content = content
        if summary is not None:  # 允许清空摘要
            self.summary = summary
        if cover is not None:  # 允许清空封面
            self.cover = cover
        if category is not None:
            self.category = category
        if tags is not None:
            self.tags = tags
        if author:
            self.author = author
        if source:
            self.source = source
        self.updated_at = datetime.now()

    def publish(self) -> None:
        """发布文章"""
        self.status = "published"
        self.publish_time = datetime.now()
        self.updated_at = datetime.now()

    def archive(self) -> None:
        """归档文章"""
        self.status = "archived"
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "summary": self.summary,
            "cover": self.cover,
            "category": self.category,
            "tags": self.tags,
            "status": self.status,
            "author": self.author,
            "source": self.source,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
            "publishTime": self.publish_time.isoformat() if self.publish_time else None,
        }


@dataclass
class ArticleVersion:
    """文章版本实体

    代表一篇文章的历史版本。

    Attributes:
        id: 版本ID
        article_id: 文章ID
        version_number: 版本号
        content: 内容快照
        changed_by: 修改者
        change_description: 修改说明
        created_at: 创建时间
    """

    id: int | None = None
    article_id: str = ""
    version_number: int = 1
    content: str = ""
    changed_by: str = ""
    change_description: str = ""
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "articleId": self.article_id,
            "versionNumber": self.version_number,
            "content": self.content,
            "changedBy": self.changed_by,
            "changeDescription": self.change_description,
            "createdAt": self.created_at.isoformat(),
        }


@dataclass
class ArticleCategory:
    """文章分类实体

    代表一个文章分类。

    Attributes:
        id: 分类ID
        name: 分类名称
        description: 描述
        parent_id: 父分类ID
        sort_order: 排序
        enabled: 是否启用
    """

    id: int | None = None
    name: str = ""
    description: str = ""
    parent_id: int | None = None
    sort_order: int = 0
    enabled: bool = True

    def enable(self) -> None:
        """启用分类"""
        self.enabled = True

    def disable(self) -> None:
        """禁用分类"""
        self.enabled = False

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "parentId": self.parent_id,
            "sortOrder": self.sort_order,
            "enabled": self.enabled,
        }
