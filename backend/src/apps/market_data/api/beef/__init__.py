"""Beef 子域 —— 路由（DDD）。

自 legacy ``backend.routers.beef`` 物理迁入（ADR-032 精神 / sktime 先例）。
路径前缀与原 legacy 完全一致（/api/beef/articles、/api/article-crawler、
/api/cifer-monitor、/api/filter、/api/meat-import、/api/system、
/api/translate、/api/wechat），前端调用零改动。

业务逻辑委托 ``market_data.infrastructure.beef_service``（已 DDD）与独立 legacy
行业新闻爬虫 ``industry_news_crawler``（Scrapy 框架，逻辑未改动，仍被 lazy import 复用）。
"""
