"""UK 数据采集器。数据来源：AHDB (deadweight prices + retail prices) + Defra (slaughter statistics)。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class UKCollector(BaseCollector):
    source_name: str = "uk"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:15"
    _TABLES: list[str] = ["uk_deadweight_prices", "uk_slaughterings", "uk_retail_prices"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 AHDB + Defra 拉取英国数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uk_defra import fetch_uk_data

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        try:
            result = await fetch_uk_data(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result.get("inserted", 0)
            total_skipped += result.get("skipped", 0)
            total_errors += result.get("errors", 0)
        except Exception as e:
            logger.exception("UK fetch failed: %s", e)
            total_errors += 1

        _success, _success_msg = evaluate_fetch_success(
            inserted=total_inserted,
            skipped=total_skipped,
            errors=total_errors,
            full_refresh=full_refresh,
            is_first_fetch=self._is_first_fetch(),
            source_name=self.source_name,
        )
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=_success,
            error_message=_success_msg,
        )
