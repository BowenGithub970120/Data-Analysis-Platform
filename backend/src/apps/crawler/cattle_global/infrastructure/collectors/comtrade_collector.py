"""Comtrade 数据采集器。

数据来源：UN Comtrade 国际贸易数据库。
采集方式：UN Comtrade API v2 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class ComtradeCollector(BaseCollector):
    """UN Comtrade 贸易数据采集器。

    采集全球牛肉及相关产品的进出口贸易数据。
    HS 编码：0201（鲜/冷藏牛肉）、0202（冻牛肉）、
           0206（牛杂碎）、160250（牛肉制品）。
    """

    source_name: str = "comtrade"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "comtrade_trade",
        "comtrade_trade_by_partner",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 UN Comtrade API 拉取贸易数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import fetch_comtrade

        try:
            result = await fetch_comtrade(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("Comtrade fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
