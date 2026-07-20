"""数据源采集器。

每个采集器继承 BaseCollector，封装数据源特定的采集逻辑。
统一接口：collect(**kwargs) → FetchResult。

包含 OECD MEAT_CONSUMP 牛肉人均消费量采集器（oecd_collector）。
"""

from backend.src.apps.crawler.cattle_global.infrastructure.collectors.agridata_collector import AgridataCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.argentina_collector import ArgentinaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.australia_collector import AustraliaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.brazil_collector import BrazilCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.canada_collector import CanadaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.cftc_cot_collector import CFTCCOTCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.climate_collector import ClimateCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.comtrade_collector import ComtradeCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.ers_feed_grains_collector import (
    ERSFeedGrainsCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.ers_livestock_outlook_collector import (
    ERSLivestockOutlookCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.europe_collector import EuropeCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.fao_collector import FAOCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.gee_ndvi_collector import GeeNdviCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.grace_collector import GraceCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.grain_futures_collector import (
    GrainFuturesCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mars_collector import MARSCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mla_collector import MLACollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.nass_cattle_inventory_collector import (
    NASSCattleInventoryCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.nass_cold_storage_collector import (
    NASSColdStorageCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.nass_pasture_condition_collector import (
    NASSPastureConditionCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.nass_pasture_crop_collector import (
    NASSPastureCropCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.new_zealand_collector import NewZealandCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.oecd_collector import OecdCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_ndvi_collector import PastureNDVICollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_pdsi_collector import PasturePDSCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_spei_collector import PastureSPEICollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_weather_125_collector import (
    PastureWeather125Collector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_weather_collector import (
    PastureWeatherCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.uruguay_collector import UruguayCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.us_drought_collector import (
    USDroughtCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.usa_collector import USACollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.wasde_collector import WasdeCollector

# 采集器名称 → 类映射，方便动态查找
COLLECTOR_REGISTRY: dict[str, type] = {
    "agridata": AgridataCollector,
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
    "mars": MARSCollector,
    "grain_futures": GrainFuturesCollector,
    "pasture_weather": PastureWeatherCollector,
    "pasture_pdsi": PasturePDSCollector,
    "pasture_spei": PastureSPEICollector,
    "pasture_ndvi": PastureNDVICollector,
    "cftc_cot": CFTCCOTCollector,
    "nass_pasture_crop": NASSPastureCropCollector,
    "nass_pasture_condition": NASSPastureConditionCollector,
    "cold_storage": NASSColdStorageCollector,
    "ers_feed_grains": ERSFeedGrainsCollector,
    "ers_livestock_outlook": ERSLivestockOutlookCollector,
    "nass_cattle_inventory": NASSCattleInventoryCollector,
    "us_drought": USDroughtCollector,
    "oecd": OecdCollector,
    "wasde": WasdeCollector,
    "gee_ndvi": GeeNdviCollector,
    "grace": GraceCollector,
    "pasture_weather_125": PastureWeather125Collector,
}

# 从 COLLECTOR_REGISTRY 推导 ALL_SOURCES，确保唯一权威来源
ALL_SOURCES: list[str] = list(COLLECTOR_REGISTRY.keys())

__all__ = [
    "AgridataCollector",
    "ArgentinaCollector",
    "AustraliaCollector",
    "BrazilCollector",
    "CanadaCollector",
    "CFTCCOTCollector",
    "ClimateCollector",
    "ComtradeCollector",
    "ERSFeedGrainsCollector",
    "ERSLivestockOutlookCollector",
    "EuropeCollector",
    "FAOCollector",
    "GrainFuturesCollector",
    "MLACollector",
    "MARSCollector",
    "NASSCattleInventoryCollector",
    "NASSColdStorageCollector",
    "NASSPastureConditionCollector",
    "NASSPastureCropCollector",
    "NewZealandCollector",
    "OecdCollector",
    "PastureNDVICollector",
    "PasturePDSCollector",
    "PastureSPEICollector",
    "PastureWeatherCollector",
    "UruguayCollector",
    "USDroughtCollector",
    "USACollector",
    "WasdeCollector",
    "GeeNdviCollector",
    "GraceCollector",
    "PastureWeather125Collector",
    "COLLECTOR_REGISTRY",
    "ALL_SOURCES",
]
