"""CFTC COT 持仓报告采集器。

数据来源：CFTC Commitments of Traders (COT) Disaggregated Futures
采集方式：CSV 下载 → 解析 → 写入 cattle_usa.db
输出表：cftc_cot
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class CFTCCOTCollector(BaseCollector):
    """CFTC COT 持仓报告采集器。

    从 CFTC 下载活牛和育肥牛期货的 COT 持仓数据，
    写入 cattle_usa.db。
    """

    source_name: str = "cftc_cot"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "weekly:SAT"

    _TABLES: list[str] = [
        "cftc_cot",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 CFTC 下载 COT 持仓数据并写入源 DB。

        Args:
            full_refresh: 是否全量刷新

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.cftc_cot_adapter import (
            fetch_cftc_cot,
        )

        try:
            result: dict[str, int] = await fetch_cftc_cot(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="cftc_cot",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("CFTC COT fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="cftc_cot",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
