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
        """从外部数据源拉取数据并写入源 DB。

        2026-08-24 数据归属规范：FAOSTAT 为联合国全球数据源（无国别区分），
        统一写入 cattle_fao.db。原散落在各国库的 FAOSTAT QCL 存栏/屠宰表
        （korea/mexico/paraguay/south_africa 各 inventory/slaughter）已迁移至此，
        本采集器承担全部 FAOSTAT 数据（价格 + 4 国 QCL）。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import run_faostat_sync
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

        # 4 国 FAOSTAT QCL（存栏/屠宰）—— 联合国数据统一落 cattle_fao.db
        for country in ("korea", "mexico", "paraguay", "south_africa"):
            try:
                r = run_faostat_sync(str(self._source_db_path), country)
                total_inserted += r.get("inserted", 0)
                total_skipped += r.get("skipped", 0)
                total_errors += r.get("errors", 0)
                logger.info("FAOSTAT QCL sync %s: %s", country, r)
            except Exception as e:  # noqa: BLE001
                logger.warning("FAOSTAT QCL sync %s failed (non-fatal): %s", country, e)
                total_errors += 1

        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=(total_errors == 0),
        )
