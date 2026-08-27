"""数据源采集器。

每个采集器继承 BaseCollector，封装数据源特定的采集逻辑。
统一接口：collect(**kwargs) → FetchResult。

包含 44 个数据源采集器（含 uk）。
"""

from backend.src.apps.crawler.cattle_global.infrastructure.collectors.agridata_collector import AgridataCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.ams_lmr_collector import AMSLMRCollector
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
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.fas_gats_collector import FASGATSCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.fas_psd_collector import FASPSDCollector

# 2026-08-27 数据治理：gee_ndvi 采集通道（GEE API）此前因 proxy 合成数据风险被禁用；
# 但 GEE/MODIS 源本身可用、pasture_ndvi 库内有真实数据（到 2025）。2026-08-27 用户指正：
# 非死源，仅采集通道待重建。当前 fetch-all 经 get_all() 跳过该源（enabled=False），
# 待重建真实 GEE 抓取后再启用。
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.gee_ndvi_collector import GeeNdviCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.grace_collector import GraceCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.grain_futures_collector import (
    GrainFuturesCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.imf_weo_collector import IMFWEOCollector

# 2026-08-24 数据治理：JapanCollector（japan_maff → UN Comtrade 单年快照）已停用，
# 日本数据统一由 JapanEstatCollector（e-Stat）负责。源码保留以便恢复。
# from backend.src.apps.crawler.cattle_global.infrastructure.collectors.japan_collector import JapanCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.japan_estat_collector import (
    JapanEstatCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.korea_collector import KoreaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mars_collector import MARSCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mexico_collector import MexicoCollector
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
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.paraguay_collector import ParaguayCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_ndvi_collector import PastureNDVICollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_pdsi_collector import PasturePDSCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_spei_collector import PastureSPEICollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_weather_125_collector import (
    PastureWeather125Collector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.pasture_weather_collector import (
    PastureWeatherCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.south_africa_collector import SouthAfricaCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.uk_collector import UKCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.uruguay_collector import UruguayCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.us_drought_collector import (
    USDroughtCollector,
)
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.usa_collector import USACollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.wasde_collector import WasdeCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.wb_pink_sheet_collector import (
    WBPinkSheetCollector,
)

# 采集器名称 → 类映射，方便动态查找
COLLECTOR_REGISTRY: dict[str, type] = {
    "agridata": AgridataCollector,
    "ams_lmr": AMSLMRCollector,
    "argentina": ArgentinaCollector,
    "brazil": BrazilCollector,
    "usa": USACollector,
    "australia": AustraliaCollector,
    "canada": CanadaCollector,
    "europe": EuropeCollector,
    "new_zealand": NewZealandCollector,
    "uruguay": UruguayCollector,
    "uk": UKCollector,
    "climate": ClimateCollector,
    "comtrade": ComtradeCollector,
    "fao": FAOCollector,
    "fas_gats": FASGATSCollector,
    "fas_psd": FASPSDCollector,
    "mla": MLACollector,
    "mars": MARSCollector,
    "mexico": MexicoCollector,
    "grain_futures": GrainFuturesCollector,
    "imf_weo": IMFWEOCollector,
    # "japan": JapanCollector,  # 2026-08-24 已停用，由 japan_estat 负责
    "japan_estat": JapanEstatCollector,
    "korea": KoreaCollector,
    "pasture_weather": PastureWeatherCollector,
    "pasture_pdsi": PasturePDSCollector,
    "pasture_spei": PastureSPEICollector,
    "pasture_ndvi": PastureNDVICollector,
    "paraguay": ParaguayCollector,
    "south_africa": SouthAfricaCollector,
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
    "wb_pink_sheet": WBPinkSheetCollector,
    "gee_ndvi": GeeNdviCollector,  # GEE/MODIS 源可用(非死源)；采集通道待重建，fetch-all 经 get_all() 跳过
    "grace": GraceCollector,
    "pasture_weather_125": PastureWeather125Collector,
}

# 从 COLLECTOR_REGISTRY 推导 ALL_SOURCES，确保唯一权威来源
ALL_SOURCES: list[str] = list(COLLECTOR_REGISTRY.keys())

__all__ = [
    "AgridataCollector",
    "AMSLMRCollector",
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
    "FASGATSCollector",
    "FASPSDCollector",
    "GrainFuturesCollector",
    "IMFWEOCollector",
    # "JapanCollector",  # 2026-08-24 已停用（japan_maff → Comtrade 快照），由 japan_estat 负责
    "JapanEstatCollector",
    "KoreaCollector",
    "MexicoCollector",
    "MLACollector",
    "MARSCollector",
    "NASSCattleInventoryCollector",
    "NASSColdStorageCollector",
    "NASSPastureConditionCollector",
    "NASSPastureCropCollector",
    "NewZealandCollector",
    "OecdCollector",
    "ParaguayCollector",
    "PastureNDVICollector",
    "PasturePDSCollector",
    "PastureSPEICollector",
    "PastureWeatherCollector",
    "SouthAfricaCollector",
    "UruguayCollector",
    "UKCollector",
    "USDroughtCollector",
    "USACollector",
    "WasdeCollector",
    "WBPinkSheetCollector",
    "GeeNdviCollector",  # GEE/MODIS 源可用(非死源)；采集通道待重建
    "GraceCollector",
    "PastureWeather125Collector",
    "COLLECTOR_REGISTRY",
    "ALL_SOURCES",
]
