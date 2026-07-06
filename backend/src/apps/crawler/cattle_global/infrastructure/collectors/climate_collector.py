"""Climate 数据采集器。

采集方式：外部数据源 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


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

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从外部数据源拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import fetch_climate

        try:
            result = await fetch_climate(self._source_db_path)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("Fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                success=False,
            )
