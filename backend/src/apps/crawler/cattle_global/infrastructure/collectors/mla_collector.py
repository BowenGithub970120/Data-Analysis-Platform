"""MLA 数据采集器。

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


class MLACollector(BaseCollector):
    """MLA 澳洲肉类畜牧数据采集器。

    采集 MLA 行业指标、价格报告、出口统计等详细数据。
    """

    source_name: str = "mla"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    # 2026-09-06 修复 B1：同 australia_collector，避免非 15 号手动更新被 SKIPPED。
    _update_frequency: str = "daily"

    _TABLES: list[str] = [
        "mla_indicators",
        "mla_report10_nlrs_slaughter",
        "mla_report1_exports",
        "mla_report3_slaughter_prod",
        "mla_report4_yardings",
        "mla_report5_indicators_by_indicator",
        "mla_report6_indicators_by_saleyard",
        "mla_report7_global_cattle",
        "mla_report8_us_domestic",
        "mla_report9_us_import",
        "mla_reports_index",
        "mla_saleyards",
    ]
    # NOTE: Dropped stale table:
    # mla_report2_herd (2015-16~2021-22)
    # 2026-08-29: mla_saleyard_prices 废弃移除（从未有写路径接入，
    # 同类数据已由 mla_report6_indicators_by_saleyard 承载）

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从外部数据源拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import fetch_australia_mla

        try:
            result = await fetch_australia_mla(self._source_db_path, full_refresh=full_refresh)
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
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("Fetch failed: %s", e)
            return self._error_result(e, table_name="external")
