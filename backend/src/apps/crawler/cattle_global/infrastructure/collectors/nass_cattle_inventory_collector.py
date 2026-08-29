"""NASS Cattle Inventory 数据采集器。

数据来源：USDA NASS Quick Stats API。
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


class NASSCattleInventoryCollector(BaseCollector):
    """USDA NASS Cattle Inventory 数据采集器。

    从 NASS Quick Stats API 拉取 Cattle Inventory 和 Calf Crop 数据，
    写入 cattle_usa.db（与 USA 共用 DB）。
    """

    source_name: str = "nass_cattle_inventory"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "semiannual:1,7"

    _TABLES: list[str] = [
        "nass_cattle_inventory",
        "nass_cattle_on_feed",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA NASS Quick Stats API 拉取 Cattle Inventory 数据并写入源 DB。

        Args:
            full_refresh: 是否全量刷新

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.nass_cattle_inventory_adapter import (
            fetch_nass_cattle_inventory,
        )

        try:
            result: dict[str, int] = await fetch_nass_cattle_inventory(self._source_db_path, full_refresh=full_refresh)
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
            logger.exception("NASS Cattle Inventory fetch failed: %s", e)
            return self._error_result(e, table_name="external")
