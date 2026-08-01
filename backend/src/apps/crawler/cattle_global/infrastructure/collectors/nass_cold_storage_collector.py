"""NASS Cold Storage 数据采集器。

数据来源：USDA NASS Quick Stats API。
采集方式：REST API → 写入源 DB（cattle_usa.db）。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class NASSColdStorageCollector(BaseCollector):
    """USDA NASS Cold Storage 数据采集器。

    从 NASS Quick Stats API 拉取 Cold Storage 冻肉库存数据，
    写入 cattle_usa.db（与 USA 共用 DB）。
    """

    source_name: str = "cold_storage"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "nass_cold_storage",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA NASS Quick Stats API 拉取 Cold Storage 数据并写入源 DB。

        Args:
            full_refresh: 是否全量刷新

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.nass_cold_storage_adapter import (
            fetch_cold_storage,
        )

        try:
            result: dict[str, int] = await fetch_cold_storage(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("NASS Cold Storage fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
