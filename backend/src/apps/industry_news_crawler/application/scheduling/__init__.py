"""
调度器模块包

包含：
- article_scheduler: 文章爬虫调度器
- monitor_scheduler: 监听爬虫调度器
"""

from backend.src.apps.industry_news_crawler.application.scheduling.article_scheduler import (
    get_status as article_status,
)
from backend.src.apps.industry_news_crawler.application.scheduling.article_scheduler import (
    shutdown_scheduler as article_shutdown,
)
from backend.src.apps.industry_news_crawler.application.scheduling.article_scheduler import (
    start_scheduler as article_start,
)
from backend.src.apps.industry_news_crawler.application.scheduling.article_scheduler import (
    stop_crawl as article_stop,
)
from backend.src.apps.industry_news_crawler.application.scheduling.article_scheduler import (
    trigger_manual as article_trigger,
)
from backend.src.apps.industry_news_crawler.application.scheduling.monitor_scheduler import (
    cancel_crawl as monitor_cancel,
)
from backend.src.apps.industry_news_crawler.application.scheduling.monitor_scheduler import (
    get_status as monitor_status,
)
from backend.src.apps.industry_news_crawler.application.scheduling.monitor_scheduler import (
    restart_scheduler as monitor_restart,
)
from backend.src.apps.industry_news_crawler.application.scheduling.monitor_scheduler import (
    shutdown_scheduler as monitor_shutdown,
)
from backend.src.apps.industry_news_crawler.application.scheduling.monitor_scheduler import (
    start_scheduler as monitor_start,
)
from backend.src.apps.industry_news_crawler.application.scheduling.monitor_scheduler import (
    trigger_manual as monitor_trigger,
)

__all__ = [
    # 文章爬虫调度
    "article_start",
    "article_shutdown",
    "article_trigger",
    "article_stop",
    "article_status",
    # 监听爬虫调度
    "monitor_start",
    "monitor_restart",
    "monitor_shutdown",
    "monitor_trigger",
    "monitor_status",
    "monitor_cancel",
]
