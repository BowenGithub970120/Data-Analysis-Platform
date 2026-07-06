"""14 个数据源采集器。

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
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mla_collector import MLACollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.new_zealand_collector import NewZealandCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.oecd_collector import OECDCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.owid_collector import OWIDCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.uruguay_collector import UruguayCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.usa_collector import USACollector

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
    "oecd": OECDCollector,
    "owid": OWIDCollector,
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
    "OECDCollector",
    "OWIDCollector",
    "UruguayCollector",
    "USACollector",
    "COLLECTOR_REGISTRY",
]
