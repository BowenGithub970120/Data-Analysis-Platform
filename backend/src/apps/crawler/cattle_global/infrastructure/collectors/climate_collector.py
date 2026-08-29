"""Climate 数据采集器。

采集方式：外部数据源 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class ClimateCollector(BaseCollector):
    """全球气候数据采集器。

    采集 NOAA/NWS 温度、降水、干旱指数（SPEI/SPI）、
    ENSO 指标、牧场土壤湿度（NASA POWER GWETPROF）等气候数据。
    """

    source_name: str = "climate"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "weekly:MON"

    _TABLES: list[str] = [
        "ao_aao",
        "mei",
        "mjo_vp200",
        "nao",
        "nasa_gistemp",
        "nino_sst",
        "nino_weekly",
        "olr",
        "oni",
        "pdo",
        "qbo",
        "soi",
        "teleconn",
        "tna_tsa",
        "tni",
        "whwp",
        "amo",  # P0: AMO 大西洋多年代际振荡
        "romi_daily",  # P0: NOAA PSL ROMI daily (real-time OLR MJO index; replaces frozen OMI)
        "nino34_bom",  # P0: BOM Relative Niño-3.4
        "atl_sst",
        "ea_wr",
        "iod",
        "iod_weekly",
        "pac_warmpool",
        "roni",
        # NOAA PSL 6 个子表
        "precip_psl",
        "tmin_psl",
        "tmax_psl",
        "wind_u_psl",
        "wind_v_psl",
        "sst_psl",
    ]
    # NOTE: Dropped stale tables (data to 2022-2024):
    # amm, noi_ext, np, openmeteo_daily_weather, openmeteo_monthly_weather,
    # spei_regional, us_pdsi_national, us_pdsi_state, us_precip_state, us_temp_state
    # Also dropped NOAA PSL tables (source stopped): amo, atl_tripole, best, car,
    # eof_pac, espi, ipo, ne_brazil_rain, nta_sst, sahel, sw_monsoon

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从外部数据源拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import (
            CLIMATE_INDICES,
            fetch_climate,
        )

        # 动态合并 CLIMATE_INDICES 中的表名与 _TABLES，避免两处硬编码不同步
        adapter_tables = {idx["table"] for idx in CLIMATE_INDICES}
        hardcoded_tables = set(self._TABLES)
        all_tables = adapter_tables | hardcoded_tables
        self._TABLES = sorted(all_tables)

        try:
            result = await fetch_climate(self._source_db_path, full_refresh=full_refresh)
            _success, _success_msg = evaluate_fetch_success(
                inserted=result.get("inserted", 0),
                skipped=result.get("skipped", 0),
                errors=result.get("errors", 0),
                full_refresh=full_refresh,
                is_first_fetch=self._is_first_fetch(),
                source_name=self.source_name,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("Fetch failed: %s", e)
            return self._error_result(e, table_name="external")
