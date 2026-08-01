"""PastureWeather125Collector — 牧场气象125点采集器。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class PastureWeather125Collector(BaseCollector):
    """牧场气象125点采集器（Open-Meteo ERA5）。

    数据源：Open-Meteo Archive API (ERA5)
    采集方式：HTTP API → JSON → 写入 cattle_climate.db
    输出表：pasture_weather_125 (point_id, region, date, temp_mean, precip_sum, humidity_mean, thi)
    频率：每日

    125个点位覆盖 7 大牧区：巴西(25)、阿根廷(20)、澳大利亚(25)、美国(25)、
    乌拉圭/巴拉圭(10)、欧洲(10)、新西兰(10)。
    """

    source_name: str = "pasture_weather_125"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "daily"

    _TABLES: list[str] = ["pasture_weather_125"]

    @property
    def _incremental_column(self) -> str:
        return "date"

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 Open-Meteo 拉取 125 点气象数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_weather_125_adapter import (
            fetch_pasture_weather_125,
        )

        try:
            result = await fetch_pasture_weather_125(self._source_db_path, full_refresh=full_refresh)

            return FetchResult(
                source_name=self.source_name,
                table_name="pasture_weather_125",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=(result.get("errors", 0) == 0),
            )
        except Exception as exc:
            logger.exception("PastureWeather125Collector: %s", exc)
            return FetchResult(
                source_name=self.source_name,
                table_name="pasture_weather_125",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
