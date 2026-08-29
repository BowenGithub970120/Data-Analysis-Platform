"""PastureSPEICollector — SPEI干旱指数采集器（从pasture_weather自算）。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class PastureSPEICollector(BaseCollector):
    """SPEI干旱指数采集器。

    从 pasture_weather_monthly 表的降水+气温数据，
    用Thornthwaite方法计算PET，再计算SPEI-01。

    数据源：pasture_weather_monthly（需先执行PastureWeather采集）
    输出表：pasture_spei (region, year, month, spei, pet, water_balance)
    频率：月度（依赖pasture_weather采集完成）
    """

    source_name: str = "pasture_spei"
    source_type: DataSourceType = DataSourceType.MANUAL_IMPORT
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = ["pasture_spei"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 pasture_weather 计算 SPEI 并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_spei_adapter import (
            fetch_pasture_spei,
        )

        try:
            result = await fetch_pasture_spei(self._source_db_path, full_refresh=full_refresh)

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
                table_name="pasture_spei",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=_success,
                error_message=_success_msg,
            )
        except Exception as exc:
            logger.exception("PastureSPEICollector: %s", exc)
            return self._error_result(exc, table_name="pasture_spei")
