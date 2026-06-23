"""爬虫领域 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Article:
    """文章聚合根

    代表一篇爬取的文章。

    Attributes:
        id: 文章ID
        title: 标题
        content: 内容
        source: 来源
        url: URL
        publish_time: 发布时间
        category: 分类
        product_type: 产品类型
        crawled_at: 爬取时间
        metadata: 元数据
    """

    id: int | None = None
    title: str = ""
    content: str = ""
    source: str = ""
    url: str = ""
    publish_time: datetime | None = None
    category: str = ""
    product_type: str = ""
    crawled_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "source": self.source,
            "url": self.url,
            "publishTime": self.publish_time.isoformat() if self.publish_time else None,
            "category": self.category,
            "productType": self.product_type,
            "crawledAt": self.crawled_at.isoformat(),
            "metadata": self.metadata,
        }


@dataclass
class CrawlTask:
    """爬取任务实体

    代表一个爬取任务。

    Attributes:
        id: 任务ID
        name: 任务名称
        source: 数据源
        status: 状态 (pending/running/completed/failed)
        config: 配置
        created_at: 创建时间
        updated_at: 更新时间
    """

    id: int | None = None
    name: str = ""
    source: str = ""
    status: str = "pending"
    config: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def mark_running(self) -> None:
        """标记为运行中"""
        self.status = "running"
        self.updated_at = datetime.now()

    def mark_completed(self) -> None:
        """标记为完成"""
        self.status = "completed"
        self.updated_at = datetime.now()

    def mark_failed(self, error: str) -> None:
        """标记为失败"""
        self.status = "failed"
        self.config["error"] = error
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "source": self.source,
            "status": self.status,
            "config": self.config,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }


@dataclass
class DataSource:
    """数据源实体

    代表一个数据采集来源。

    Attributes:
        id: 数据源ID
        name: 名称
        url: URL
        source_type: 类型 (web/api/rss)
        enabled: 是否启用
        last_crawled: 最后爬取时间
    """

    id: int | None = None
    name: str = ""
    url: str = ""
    source_type: str = "web"
    enabled: bool = True
    last_crawled: datetime | None = None

    def enable(self) -> None:
        """启用数据源"""
        self.enabled = True

    def disable(self) -> None:
        """禁用数据源"""
        self.enabled = False

    def update_last_crawled(self) -> None:
        """更新最后爬取时间"""
        self.last_crawled = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "sourceType": self.source_type,
            "enabled": self.enabled,
            "lastCrawled": self.last_crawled.isoformat() if self.last_crawled else None,
        }
