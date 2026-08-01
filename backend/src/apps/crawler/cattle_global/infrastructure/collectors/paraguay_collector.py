"""Paraguay 数据采集器。数据来源：SENACSA。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class ParaguayCollector(BaseCollector):
    source_name: str = "paraguay"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:15"
    _TABLES: list[str] = ["paraguay_slaughter", "paraguay_exports"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.paraguay_senacsa import fetch_paraguay

        try:
            result = await fetch_paraguay(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("Paraguay fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name, table_name="external", rows_inserted=0, rows_errors=1, success=False
            )
