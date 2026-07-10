"""Cattle Global 仓储实现包。

将原有的 repositories.py 拆分为独立模块：
- _base_repositories: 原有的 4 个仓储实现（DataSource, FetchTask, CrawlCheckpoint, DataQuery）
- crawl_log_repository: 采集日志仓储（CrawlLogRepository）
"""

from backend.src.apps.crawler.cattle_global.infrastructure.repositories._base_repositories import (  # noqa: F401
    _SOURCE_META,
    SqlCrawlCheckpointRepository,
    SqlDataQueryRepository,
    SqlDataSourceRepository,
    SqlFetchTaskRepository,
)
from backend.src.apps.crawler.cattle_global.infrastructure.repositories.crawl_log_repository import (  # noqa: F401
    CrawlLogRepository,
)

__all__ = [
    "SqlDataSourceRepository",
    "SqlFetchTaskRepository",
    "SqlCrawlCheckpointRepository",
    "SqlDataQueryRepository",
    "CrawlLogRepository",
    "_SOURCE_META",
]
