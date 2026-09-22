"""Beef 子域 —— 路由（DDD）。

自 legacy ``backend.routers.beef`` 物理迁入（ADR-032 精神 / sktime 先例）。
路径前缀与原 legacy 完全一致（/api/v1/beef/articles、/api/v1/article-crawler、
/api/v1/cifer-monitor、/api/v1/filter、/api/v1/meat-import、/api/v1/system、
/api/v1/translate、/api/v1/wechat），前端调用零改动。

业务逻辑委托 ``market_data.infrastructure.beef_service``（已 DDD）与独立 legacy
爬虫 ``beef_crawler``（必孚爬虫，逻辑未改动，仍被 lazy import 复用）。
"""
