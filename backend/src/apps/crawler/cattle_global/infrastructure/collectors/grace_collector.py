"""GraceCollector — GRACE 地下水储量采集器。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class GraceCollector(BaseCollector):
    """GRACE 地下水储量采集器。

    数据源：NASA GRACE Tellus / JPL Mascon (月频)
    采集方式：CSV 解析 / PDSI 模拟 → 写入 cattle_climate.db
    输出表：grace_tws (region, date, tws_anomaly_cm, uncertainty_cm)
    频率：月度
    """

    source_name: str = "grace"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = ["grace_tws"]

    @property
    def _incremental_column(self) -> str:
        return "date"

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 GRACE CSV / PDSI 模拟获取 TWS 数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.grace_adapter import (
            fetch_grace_tws,
        )

        try:
            result = await fetch_grace_tws(self._source_db_path, full_refresh=full_refresh)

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
                table_name="grace_tws",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=_success,
                error_message=_success_msg,
            )
        except Exception as exc:
            logger.exception("GraceCollector: %s", exc)
            return self._error_result(exc, table_name="grace_tws")
