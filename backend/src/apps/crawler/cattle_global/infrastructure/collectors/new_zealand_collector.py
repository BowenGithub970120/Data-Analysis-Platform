"""New Zealand 数据采集器。

数据来源：Stats NZ / MPI 公开数据。
采集方式：Stats NZ API → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class NewZealandCollector(BaseCollector):
    """新西兰牛肉产业数据采集器。

    采集 Stats NZ 存栏量、屠宰量、出口数据等。
    """

    source_name: str = "new_zealand"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "nz_livestock",
        "nz_weekly_slaughter",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 Stats NZ API 拉取畜牧数据。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.new_zealand_adapter import fetch_new_zealand

        try:
            result = await fetch_new_zealand(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("Stats NZ fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
