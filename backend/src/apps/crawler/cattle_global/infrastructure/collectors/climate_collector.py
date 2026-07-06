"""Climate 数据采集器。

数据来源：NOAA / NASA / ERA5 公开气候数据。
采集方式：API / CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class ClimateCollector(BaseCollector):
    """全球气候数据采集器。

    采集 NOAA/NWS 温度、降水、干旱指数（SPEI/SPI）、
    ENSO 指标、牧场植被指数（NDVI）等气候数据。
    """

    source_name: str = "climate"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "amm",
        "amo",
        "ao_aao",
        "atl_sst",
        "atl_tripole",
        "best",
        "car",
        "ea_wr",
        "eof_pac",
        "espi",
        "iod",
        "ipo",
        "mei",
        "mjo_vp200",
        "nao",
        "nasa_gistemp",
        "ne_brazil_rain",
        "nino_sst",
        "nino_weekly",
        "noi_ext",
        "np",
        "nta_sst",
        "olr",
        "oni",
        "openmeteo_daily_weather",
        "openmeteo_monthly_weather",
        "pac_warmpool",
        "pdo",
        "qbo",
        "sahel",
        "soi",
        "spei_regional",
        "sw_monsoon",
        "teleconn",
        "tna_tsa",
        "tni",
        "us_pdsi_national",
        "us_pdsi_state",
        "us_precip_state",
        "us_temp_state",
        "whwp",
    ]
