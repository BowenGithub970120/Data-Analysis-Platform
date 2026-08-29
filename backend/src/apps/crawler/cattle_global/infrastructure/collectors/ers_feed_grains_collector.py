"""ERS Feed Grains 数据采集器。

数据来源：USDA ERS Feed Grains Yearbook (CSV/XLSX)。
采集方式：HTTP CSV 下载 → 解析 → 写入源 DB（cattle_usa.db）。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class ERSFeedGrainsCollector(BaseCollector):
    """USDA ERS Feed Grains Yearbook 数据采集器。

    从 ERS 公开 CSV 拉取玉米、大豆、小麦等饲料谷物的
    Feed Use, Production, Stocks 数据，
    写入 cattle_usa.db（与 USA 共用 DB）。
    """

    source_name: str = "ers_feed_grains"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "ers_feed_grains",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA ERS Feed Grains Yearbook CSV 拉取数据并写入源 DB。

        Args:
            full_refresh: 是否全量刷新

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.ers_feed_grains_adapter import (
            fetch_ers_feed_grains,
        )

        try:
            result: dict[str, int] = await fetch_ers_feed_grains(self._source_db_path, full_refresh=full_refresh)
            _success, _success_msg = evaluate_fetch_success(
                inserted=result.get("inserted", 0),
                skipped=result.get("skipped", 0),
                errors=result.get("errors", 0),
                full_refresh=full_refresh,
                is_first_fetch=self._is_first_fetch(),
                source_name=self.source_name,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("ERS Feed Grains fetch failed: %s", e)
            return self._error_result(e, table_name="external")
