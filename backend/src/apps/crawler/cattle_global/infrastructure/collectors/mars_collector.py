"""MARS 数据采集器。

数据来源：USDA AMS MARS API (My Market News)。
采集方式：REST API → 写入源 DB（cattle_usa.db）。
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


class MARSCollector(BaseCollector):
    """USDA MARS 市场数据采集器。

    从 MARS API 拉取 Boxed Beef Cutout + Feeder Cattle +
    Weekly Slaughter + Feedlot Cost 数据，
    写入 cattle_usa.db（与 USA 共用 DB）。
    """

    source_name: str = "mars"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "daily"

    _TABLES: list[str] = [
        "mars_boxed_beef",
        "mars_feeder_cattle",
        "mars_weekly_slaughter",
        "mars_feedlot_cost",
        "mars_direct_slaughter",
        "mars_daily_summary",
        "usda_weekly_meat_production",  # SJ_LS712 周度肉类产量报告
    ]

    @property
    def _incremental_column(self) -> str:
        """MARS 表和 usda_weekly_meat_production 均使用 report_date 作为增量列。"""
        return "report_date"

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA MARS API 拉取最新数据并写入源 DB。

        Args:
            full_refresh: 是否全量刷新（当前 MARS adapter 总是全量拉取）

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter import fetch_mars

        try:
            result: dict[str, int] = await fetch_mars(self._source_db_path, full_refresh=full_refresh)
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
            logger.exception("MARS fetch failed: %s", e)
            return self._error_result(e, table_name="external")
