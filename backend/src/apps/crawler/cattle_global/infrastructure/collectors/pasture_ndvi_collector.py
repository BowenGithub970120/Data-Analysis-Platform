"""PastureNDVICollector — 牧区植被指数采集器（NASA POWER）。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class PastureNDVICollector(BaseCollector):
    """牧区植被指数采集器（NASA POWER）。

    数据源：NASA POWER API (AG community)
    采集方式：HTTP API → JSON → 写入 cattle_climate.db
    输出表：pasture_ndvi (region, year, month, soil_moisture, evapotranspiration, temp)
    频率：月度

    注意：NASA POWER不直接提供NDVI，使用GWETPROF(剖面土壤湿度)作为植被代理指标。
    土壤湿度高=牧草生长条件好，低=干旱压力。
    """

    source_name: str = "pasture_ndvi"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:5"

    _TABLES: list[str] = ["pasture_ndvi"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 NASA POWER 拉取牧区植被代理数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_ndvi_adapter import (
            fetch_pasture_ndvi,
        )

        try:
            result = await fetch_pasture_ndvi(self._source_db_path, full_refresh=full_refresh)

            return FetchResult(
                source_name=self.source_name,
                table_name="pasture_ndvi",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=(result.get("errors", 0) == 0),
            )
        except Exception as exc:
            logger.exception("PastureNDVICollector: %s", exc)
            return FetchResult(
                source_name=self.source_name,
                table_name="pasture_ndvi",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
