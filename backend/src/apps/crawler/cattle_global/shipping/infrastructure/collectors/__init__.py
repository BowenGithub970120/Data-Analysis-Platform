"""Shipping 数据采集器。

每个采集器继承 BaseCollector，封装数据源特定的采集逻辑。
统一接口：collect(**kwargs) → FetchResult。

包含 6 个海运运价指数采集器：
- CicfiCollector  — CICFI 中国进口集装箱运价指数
- ScfiCollector   — SCFI 上海出口集装箱运价指数
- CcfiCollector   — CCFI 中国出口集装箱运价指数
- BdiCollector    — BDI 波罗的海干散货运价指数
- BdtiCollector   — BDTI 波罗的海油轮运价指数
- WciCollector    — WCI Drewry 世界集装箱运价指数（含冷藏集装箱）
"""

from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.bdi_collector import BdiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.bdti_collector import BdtiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.ccfi_collector import CcfiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.cicfi_collector import CicfiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.scfi_collector import ScfiCollector
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors.wci_collector import WciCollector

# 采集器名称 → 类映射
COLLECTOR_REGISTRY: dict[str, type] = {
    "cicfi": CicfiCollector,
    "scfi": ScfiCollector,
    "ccfi": CcfiCollector,
    "bdi": BdiCollector,
    "bdti": BdtiCollector,
    "wci": WciCollector,
}


def get_collector(source: str, repository=None):
    """根据数据源名称获取对应的采集器实例。

    注意：collector 内部通过 adapter 自行写入 shipping_freight.db，
    不需要 ShippingRepository。repository 参数保留仅为兼容性，不再传入
    collector 构造函数。

    Args:
        source: 数据源名称（不区分大小写）
        repository: 保留参数（已废弃，不再使用）

    Returns:
        采集器实例

    Raises:
        ValueError: 未知的数据源
    """
    source_lower = source.lower()
    collector_cls = COLLECTOR_REGISTRY.get(source_lower)
    if collector_cls is None:
        available = ", ".join(COLLECTOR_REGISTRY.keys())
        raise ValueError(f"未知的数据源 '{source}'，可用数据源: {available}")
    # collector 通过 adapter 自行写入 DB，不需要 repository/db_session
    return collector_cls()


__all__ = [
    "CicfiCollector",
    "ScfiCollector",
    "CcfiCollector",
    "BdiCollector",
    "BdtiCollector",
    "WciCollector",
    "COLLECTOR_REGISTRY",
    "get_collector",
]
