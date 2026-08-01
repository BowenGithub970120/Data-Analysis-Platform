"""GeeNdviCollector — 植被指数采集器（NASA POWER MODIS代理）。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class GeeNdviCollector(BaseCollector):
    """GEE NDVI 植被指数采集器（NASA POWER 代理）。

    数据源：NASA POWER API (AG community) — GWETPROF 土壤湿度作为 NDVI 代理
    采集方式：HTTP API → JSON → 写入 cattle_climate.db
    输出表：gee_ndvi (region, date, ndvi, evi, soil_moisture, evapotranspiration, ndvi_anomaly)
    频率：每日
    """

    source_name: str = "gee_ndvi"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "16days"

    _TABLES: list[str] = ["gee_ndvi"]

    @property
    def _incremental_column(self) -> str:
        return "date"

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 NASA POWER 拉取植被代理数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.gee_ndvi_adapter import (
            fetch_gee_ndvi,
        )

        try:
            result = await fetch_gee_ndvi(self._source_db_path, full_refresh=full_refresh)

            return FetchResult(
                source_name=self.source_name,
                table_name="gee_ndvi",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=(result.get("errors", 0) == 0),
            )
        except Exception as exc:
            logger.exception("GeeNdviCollector: %s", exc)
            return FetchResult(
                source_name=self.source_name,
                table_name="gee_ndvi",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
