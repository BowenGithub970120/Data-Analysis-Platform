"""IMF WEO 数据采集器。

数据来源：IMF World Economic Outlook
采集方式：REST API → 写入 cattle_global.db
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class IMFWEOCollector(BaseCollector):
    """IMF World Economic Outlook 宏观数据采集器。

    从 IMF WEO API 拉取 GDP、CPI、人口等宏观指标，
    覆盖 15 个主要牛肉贸易国，
    写入 cattle_global.db。
    """

    source_name: str = "imf_weo"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "semiannual:4,10"

    _TABLES: list[str] = [
        "imf_weo",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 IMF WEO API 拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.imf_weo import (
            fetch_imf_weo,
        )

        try:
            result: dict[str, int] = await fetch_imf_weo(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="imf_weo",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("IMF WEO fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="imf_weo",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
