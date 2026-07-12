"""Services 层：数据采集器。"""

from backend.src.apps.crawler.cattle_global.services.usda_price_collector import (
    USDAPriceCollector,
)

__all__ = ["USDAPriceCollector"]
