"""NASS 牧草状况采集器。

数据来源：USDA NASS Quick Stats API
采集方式：REST API → JSON → 写入 cattle_usa.db
输出表：nass_pasture_condition
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class NASSPastureConditionCollector(BaseCollector):
    """NASS 牧草状况采集器。

    从 USDA NASS Quick Stats API 拉取每周各州牧草优良率，
    写入 cattle_usa.db。
    """

    source_name: str = "nass_pasture_condition"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "weekly:MON"

    _TABLES: list[str] = [
        "nass_pasture_condition",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA NASS Quick Stats API 拉取牧草状况数据并写入源 DB。

        Args:
            full_refresh: 是否全量刷新

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.nass_pasture_crop_adapter import (
            fetch_nass_pasture_condition,
        )

        try:
            result: dict[str, int] = await fetch_nass_pasture_condition(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("NASS Pasture Condition fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
