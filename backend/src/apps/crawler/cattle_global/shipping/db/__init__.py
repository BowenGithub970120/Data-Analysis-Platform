"""海运运价模块 ORM 模型 —— SQLAlchemy 2.0 Mapped 类型注解。

对应独立数据库 shipping_freight.db 中的四张表：
  - shipping_routes     → 航线定义
  - shipping_prices     → 运价指数数据
  - shipping_crawl_logs → 采集日志
  - scfis_futures       → SCFIS 欧线期货 OHLCV 数据
"""

from backend.src.apps.crawler.cattle_global.shipping.db.models import (  # noqa: F401
    ScfisFuturesORM,
    ShippingCrawlLogORM,
    ShippingPriceORM,
    ShippingRouteORM,
)

__all__ = [
    "ShippingRouteORM",
    "ShippingPriceORM",
    "ShippingCrawlLogORM",
    "ScfisFuturesORM",
]
