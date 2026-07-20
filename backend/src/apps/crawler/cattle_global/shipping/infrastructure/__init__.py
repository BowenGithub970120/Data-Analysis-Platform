"""基础设施层 —— Collector、Adapter、Repository 实现。

子模块：
- collectors/   — 5 个 BaseCollector 子类（CICFI/SCFI/CCFI/BDI/BDTI）
- adapters/     — 5 个外部数据适配器（纯函数，HTTP+解析→写入源DB）
- repositories/ — ShippingRepository 具体实现（SQLAlchemy 异步）
"""

from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters import (
    fetch_bdi,
    fetch_bdti,
    fetch_ccfi,
    fetch_cicfi,
    fetch_scfi,
)
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import (
    BdiCollector,
    BdtiCollector,
    CcfiCollector,
    CicfiCollector,
    COLLECTOR_REGISTRY,
    ScfiCollector,
)
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.repositories import SqlShippingRepository

__all__ = [
    # Adapters
    "fetch_cicfi",
    "fetch_scfi",
    "fetch_ccfi",
    "fetch_bdi",
    "fetch_bdti",
    # Collectors
    "CicfiCollector",
    "ScfiCollector",
    "CcfiCollector",
    "BdiCollector",
    "BdtiCollector",
    "COLLECTOR_REGISTRY",
    # Repository
    "SqlShippingRepository",
]
