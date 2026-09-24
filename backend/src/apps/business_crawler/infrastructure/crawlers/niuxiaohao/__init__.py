"""牛小号 爬虫模块 — 直写 market_prices.db

与微信小程序爬虫 (backend/crawlers/miniapp/) 完全隔离，
不共享 base_crawler.py 或 wechat_miniapp.db。
"""

from backend.src.apps.business_crawler.infrastructure.crawlers.niuxiaohao.crawler import NiuxiaohaoCrawler

__all__ = ["NiuxiaohaoCrawler"]
