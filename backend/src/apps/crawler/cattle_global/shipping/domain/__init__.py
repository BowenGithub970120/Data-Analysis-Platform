"""领域层：海运运价核心业务实体、值对象、仓储接口。

纯 Python 实现，不依赖任何 ORM 或框架。
"""

from backend.src.apps.crawler.cattle_global.shipping.domain.entities import (
    CrawlLog,
    ShippingPrice,
    ShippingRoute,
)
from backend.src.apps.crawler.cattle_global.shipping.domain.repositories import (
    ShippingRepository,
)
from backend.src.apps.crawler.cattle_global.shipping.domain.value_objects import (
    DataSource,
)

__all__ = [
    "ShippingRoute",
    "ShippingPrice",
    "CrawlLog",
    "DataSource",
    "ShippingRepository",
]
