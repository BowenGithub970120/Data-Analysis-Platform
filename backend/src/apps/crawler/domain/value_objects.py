"""爬虫领域 - 值对象"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class CrawlConfig:
    """爬取配置值对象

    Attributes:
        timeout: 超时时间（秒）
        retry_count: 重试次数
        proxy_enabled: 是否使用代理
        user_agent: User-Agent
        headers: 请求头
    """

    timeout: int = 30
    retry_count: int = 3
    proxy_enabled: bool = False
    user_agent: str = "Mozilla/5.0"
    headers: dict[str, str] = None

    def __post_init__(self):
        if self.headers is None:
            object.__setattr__(self, "headers", {})

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "timeout": self.timeout,
            "retryCount": self.retry_count,
            "proxyEnabled": self.proxy_enabled,
            "userAgent": self.user_agent,
            "headers": self.headers,
        }


@dataclass(frozen=True)
class FilterCriteria:
    """过滤条件值对象

    Attributes:
        keywords: 关键词列表
        date_from: 起始日期
        date_to: 结束日期
        categories: 分类列表
        min_length: 最小长度
    """

    keywords: list[str] = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    categories: list[str] = None
    min_length: int = 0

    def __post_init__(self):
        if self.keywords is None:
            object.__setattr__(self, "keywords", [])
        if self.categories is None:
            object.__setattr__(self, "categories", [])

    def matches(self, article: Any) -> bool:
        """检查文章是否匹配过滤条件"""
        # 检查关键词
        if self.keywords and not any(
            kw in (article.title or "") or kw in (article.content or "") for kw in self.keywords
        ):
            return False

        # 检查日期范围
        if self.date_from and article.publish_time and article.publish_time < self.date_from:
            return False
        if self.date_to and article.publish_time and article.publish_time > self.date_to:
            return False

        # 检查分类
        if self.categories and article.category not in self.categories:
            return False

        # 检查最小长度
        return not len(article.content) < self.min_length

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "keywords": self.keywords,
            "dateFrom": self.date_from.isoformat() if self.date_from else None,
            "dateTo": self.date_to.isoformat() if self.date_to else None,
            "categories": self.categories,
            "minLength": self.min_length,
        }


@dataclass(frozen=True)
class CrawlResult:
    """爬取结果值对象

    Attributes:
        success: 是否成功
        article_count: 文章数量
        error_message: 错误信息
        duration: 耗时（秒）
        timestamp: 时间戳
    """

    success: bool = True
    article_count: int = 0
    error_message: str = ""
    duration: float = 0.0
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, "timestamp", datetime.now())

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "articleCount": self.article_count,
            "errorMessage": self.error_message,
            "duration": self.duration,
            "timestamp": self.timestamp.isoformat(),
        }
