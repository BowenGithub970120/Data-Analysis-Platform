"""OECD 数据采集器。

采集方式：外部数据源 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class OECDCollector(BaseCollector):
    """OECD 农业统计采集器。

    采集 OECD-FAO Agricultural Outlook 中的牛肉产量、
    消费、价格、贸易等预测和统计数据。
    """

    source_name: str = "oecd"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = []
    # NOTE: OECD collector is deprecated. cattle_oecd.db was deleted (empty, no active data source).
    # If OECD data is needed in the future, re-create the DB and populate _TABLES.

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从外部数据源拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_oecd

        try:
            result = await fetch_oecd(self._source_db_path)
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
