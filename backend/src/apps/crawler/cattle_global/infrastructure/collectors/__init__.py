"""12 个数据源采集器（OECD 已于 2026-07-10 彻底移除）。

每个采集器继承 BaseCollector，封装数据源特定的采集逻辑。
统一接口：collect(**kwargs) → FetchResult。
"""

from backend.src.apps.crawler.cattle_global.infrastructure.collectors.argentina_collector import ArgentinaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.australia_collector import AustraliaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.brazil_collector import BrazilCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.canada_collector import CanadaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.climate_collector import ClimateCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.comtrade_collector import ComtradeCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.europe_collector import EuropeCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.fao_collector import FAOCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.grain_futures_collector import (
    GrainFuturesCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mla_collector import MLACollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.new_zealand_collector import NewZealandCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_ndvi_collector import PastureNDVICollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_pdsi_collector import PasturePDSCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_spei_collector import PastureSPEICollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_weather_collector import (
    PastureWeatherCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.uruguay_collector import UruguayCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.usa_collector import USACollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.usda_psd_collector import (
    UsdaPsdCollector,
)

# 采集器名称 → 类映射，方便动态查找
COLLECTOR_REGISTRY: dict[str, type] = {
    "argentina": ArgentinaCollector,
    "brazil": BrazilCollector,
    "usa": USACollector,
    "australia": AustraliaCollector,
    "canada": CanadaCollector,
    "europe": EuropeCollector,
    "new_zealand": NewZealandCollector,
    "uruguay": UruguayCollector,
    "climate": ClimateCollector,
    "comtrade": ComtradeCollector,
    "fao": FAOCollector,
    "mla": MLACollector,
    "grain_futures": GrainFuturesCollector,
    "pasture_weather": PastureWeatherCollector,
    "pasture_pdsi": PasturePDSCollector,
    "pasture_spei": PastureSPEICollector,
    "pasture_ndvi": PastureNDVICollector,
    "usda_psd": UsdaPsdCollector,
}

__all__ = [
    "ArgentinaCollector",
    "AustraliaCollector",
    "BrazilCollector",
    "CanadaCollector",
    "ClimateCollector",
    "ComtradeCollector",
    "EuropeCollector",
    "FAOCollector",
    "MLACollector",
    "NewZealandCollector",
    "UruguayCollector",
    "USACollector",
    "UsdaPsdCollector",
    "COLLECTOR_REGISTRY",
]
