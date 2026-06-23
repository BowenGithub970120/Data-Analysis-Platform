"""文章管理领域 - 值对象"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class ArticleMetadata:
    """文章元数据值对象

    Attributes:
        word_count: 字数
        read_time: 阅读时间（分钟）
        views: 浏览量
        likes: 点赞数
        comments: 评论数
    """

    word_count: int = 0
    read_time: int = 0
    views: int = 0
    likes: int = 0
    comments: int = 0

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "wordCount": self.word_count,
            "readTime": self.read_time,
            "views": self.views,
            "likes": self.likes,
            "comments": self.comments,
        }


@dataclass(frozen=True)
class PublishConfig:
    """发布配置值对象

    Attributes:
        allow_comments: 是否允许评论
        is_top: 是否置顶
        is_recommend: 是否推荐
        publish_time: 发布时间（定时发布）
    """

    allow_comments: bool = True
    is_top: bool = False
    is_recommend: bool = False
    publish_time: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "allowComments": self.allow_comments,
            "isTop": self.is_top,
            "isRecommend": self.is_recommend,
            "publishTime": self.publish_time.isoformat() if self.publish_time else None,
        }


@dataclass(frozen=True)
class SearchCriteria:
    """搜索条件值对象

    Attributes:
        keyword: 关键词
        category: 分类
        tags: 标签列表
        status: 状态
        author: 作者
        date_from: 起始日期
        date_to: 结束日期
        sort_by: 排序字段
        sort_order: 排序方向
    """

    keyword: str = ""
    category: str = ""
    tags: list[str] = None
    status: str = ""
    author: str = ""
    date_from: datetime | None = None
    date_to: datetime | None = None
    sort_by: str = "created_at"
    sort_order: str = "desc"

    def __post_init__(self):
        if self.tags is None:
            object.__setattr__(self, "tags", [])

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "keyword": self.keyword,
            "category": self.category,
            "tags": self.tags,
            "status": self.status,
            "author": self.author,
            "dateFrom": self.date_from.isoformat() if self.date_from else None,
            "dateTo": self.date_to.isoformat() if self.date_to else None,
            "sortBy": self.sort_by,
            "sortOrder": self.sort_order,
        }


@dataclass(frozen=True)
class Pagination:
    """分页值对象

    Attributes:
        page: 当前页
        page_size: 每页大小
        total: 总记录数
    """

    page: int = 1
    page_size: int = 10
    total: int = 0

    @property
    def offset(self) -> int:
        """计算偏移量"""
        return (self.page - 1) * self.page_size

    @property
    def total_pages(self) -> int:
        """计算总页数"""
        if self.page_size == 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "page": self.page,
            "pageSize": self.page_size,
            "total": self.total,
            "totalPages": self.total_pages,
        }
