"""
牛肉信息系统路由包
路由重整 (2026-05-25):
  - article_crawler.py — 文章爬虫控制 + 调度 (合并 system_router crawl + crawl.py)
  - translate.py — 翻译配置 (从 system_router 迁出)
  - cifer_monitor.py — 海关总署CIFER监控 (从 monitor.py 独立)
  - meat_import.py — 输华肉类名单监控 (从 monitor.py 独立)
  - system_router.py — 仅 /metrics (瘦身)
"""

from backend.routers.beef.article_crawler import router as article_crawler_router
from backend.routers.beef.articles import router as articles_router
from backend.routers.beef.cifer_monitor import router as cifer_monitor_router
from backend.routers.beef.filter import router as filter_router
from backend.routers.beef.meat_import import router as meat_import_router
from backend.routers.beef.system_router import router as system_router
from backend.routers.beef.translate import router as translate_router
from backend.routers.beef.wechat import router as wechat_router

__all__ = [
    "article_crawler_router",
    "articles_router",
    "cifer_monitor_router",
    "filter_router",
    "meat_import_router",
    "system_router",
    "translate_router",
    "wechat_router",
]
