"""Cattle Global DDD 基础设施层。

提供仓储实现、采集器基类和 14 个数据源采集器。
"""

from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    SqlCrawlCheckpointRepository,
    SqlDataQueryRepository,
    SqlDataSourceRepository,
    SqlFetchTaskRepository,
)

__all__ = [
    # 仓储实现
    "SqlDataSourceRepository",
    "SqlFetchTaskRepository",
    "SqlCrawlCheckpointRepository",
    "SqlDataQueryRepository",
    # 采集器基类
    "BaseCollector",
]
