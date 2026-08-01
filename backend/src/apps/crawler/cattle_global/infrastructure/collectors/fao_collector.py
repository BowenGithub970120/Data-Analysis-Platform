"""FAO 数据采集器。

采集方式：外部数据源 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class FAOCollector(BaseCollector):
    """FAO 全球农业数据采集器。

    采集 FAOSTAT 畜牧业生产、贸易、价格、粮食平衡表等数据。
    """

    source_name: str = "fao"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "annual:3"

    _TABLES: list[str] = [
        "fao_prices",
        "fao_production_crops_livestock_e_areacodes",
        "fao_production_crops_livestock_e_elements",
        "fao_production_crops_livestock_e_flags",
        "fao_production_crops_livestock_e_itemcodes",
    ]
    # NOTE: Dropped stale tables:
    # fao_production_crops_livestock (1961-2024, 4M rows), fao_value_of_production (1961-2024)

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从外部数据源拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_fao

        try:
            result = await fetch_fao(self._source_db_path, full_refresh=full_refresh)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("Fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
