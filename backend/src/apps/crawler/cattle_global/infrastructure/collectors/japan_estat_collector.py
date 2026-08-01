"""Japan e-Stat 数据采集器。数据来源：e-Stat API v3.0（MAFF 畜产统计）。

与 japan_collector.py（使用 MAFF 页面 + Comtrade）互补，
此采集器专门通过 e-Stat REST API 获取日本官方统计的结构化数据。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class JapanEstatCollector(BaseCollector):
    """Japan e-Stat API 数据采集器。

    数据来源：e-Stat API v3.0
    - 屠宰统计（japan_estat_slaughter）
    - 生产统计（japan_estat_production）
    - 价格统计（japan_estat_price）
    - 存栏统计（japan_estat_inventory）
    - 贸易统计（japan_estat_trade）
    """

    source_name: str = "japan_estat"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"
    _TABLES: list[str] = [
        "japan_estat_slaughter",
        "japan_estat_production",
        "japan_estat_price",
        "japan_estat_inventory",
        "japan_estat_trade",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.japan_estat import (
            fetch_japan_estat,
        )

        try:
            result = await fetch_japan_estat(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("Japan e-Stat fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
