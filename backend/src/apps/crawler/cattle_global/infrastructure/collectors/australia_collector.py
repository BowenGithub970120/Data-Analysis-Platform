"""Australia 数据采集器。

数据来源：MLA (Meat & Livestock Australia) / ABS 公开数据。
采集方式：ABS SDMX API → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class AustraliaCollector(BaseCollector):
    """澳大利亚牛肉产业数据采集器。

    采集 MLA 屠宰量、存栏量、出口数据，
    以及 ABS 农业统计等。
    """

    source_name: str = "australia"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "aus_export_price_idx",
        "aus_meat_prod_v2",
        "aus_slaughter_v2",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 ABS SDMX + MLA API 拉取澳大利亚畜牧数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_abs import fetch_australia_abs
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import fetch_australia_mla

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        # ABS
        try:
            result = await fetch_australia_abs(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("ABS fetch failed: %s", e)
            total_errors += 1

        # MLA
        try:
            result = await fetch_australia_mla(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("MLA fetch failed: %s", e)
            total_errors += 1

        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=(total_errors == 0),
        )
