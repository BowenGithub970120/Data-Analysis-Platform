"""FAO 数据采集器。

采集方式：外部数据源 → 源 DB → 增量同步到目标 DB。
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
        """从外部数据源拉取数据并写入源 DB。

        2026-08-27 政策收紧（数据真实性红线）：
        FAOSTAT 4 国 QCL 替代表同步（korea/mexico/paraguay/south_africa 的
        korea_hanwoo/mexico_slaughter 等 8 张表）已整体移除 —— 4 国数据只应来自
        各自真实源（KREI/SENASICA/SENACSA/DAFF），禁止用 FAOSTAT 数据替代。
        本采集器仅保留 FAOSTAT 独立源：fao_prices / faostat_trade。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_fao

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        try:
            result = await fetch_fao(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("Fetch failed: %s", e)
            total_errors += 1

        _success, _success_msg = evaluate_fetch_success(
            inserted=total_inserted,
            skipped=total_skipped,
            errors=total_errors,
            full_refresh=full_refresh,
            is_first_fetch=self._is_first_fetch(),
            source_name=self.source_name,
        )
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=_success,
            error_message=_success_msg,
        )
