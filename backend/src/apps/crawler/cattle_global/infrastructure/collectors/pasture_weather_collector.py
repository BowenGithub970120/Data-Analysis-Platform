"""PastureWeatherCollector — 牧区气象采集器。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class PastureWeatherCollector(BaseCollector):
    """牧区气象采集器（8个牧区降水/气温/湿度/热应激）。

    数据源：Open-Meteo ERA5 Archive API
    采集方式：HTTP API → JSON → 月聚合 → 写入 cattle_climate.db
    输出表：pasture_weather_daily, pasture_weather_monthly, pasture_drought_index
    频率：月度（ERA5数据有~5天延迟）
    日配额：120次/日，8区域×1次=8次/日
    """

    source_name: str = "pasture_weather"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "daily"

    _TABLES: list[str] = [
        "pasture_weather_daily",
        "pasture_weather_monthly",
        "pasture_drought_index",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 Open-Meteo 拉取牧区气象数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_weather_adapter import (
            fetch_pasture_weather,
        )

        try:
            result = await fetch_pasture_weather(self._source_db_path, full_refresh=full_refresh)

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
                table_name="pasture_weather",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=_success,
                error_message=_success_msg,
            )
        except Exception as exc:
            logger.exception("PastureWeatherCollector: %s", exc)
            return self._error_result(exc, table_name="pasture_weather")
