"""PasturePDSCollector — 美国PDSI干旱指数采集器。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class PasturePDSCollector(BaseCollector):
    """美国PDSI干旱指数采集器（NCEI Climate at a Glance）。

    数据源：NCEI CAG API
    采集方式：HTTP API → JSON/HTML → 解析 → 写入 cattle_climate.db
    输出表：us_pdsi_state (state_code, year, month, pdsi)
    覆盖范围：美国18个主要养牛州
    频率：月度
    """

    source_name: str = "pasture_pdsi"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:5"

    _TABLES: list[str] = ["us_pdsi_state"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 NCEI 拉取美国各州PDSI数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_pdsi_adapter import (
            fetch_pasture_pdsi,
        )

        try:
            result = await fetch_pasture_pdsi(self._source_db_path, full_refresh=full_refresh)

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
                table_name="us_pdsi_state",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=_success,
                error_message=_success_msg,
            )
        except Exception as exc:
            logger.exception("PasturePDSCollector: %s", exc)
            return self._error_result(exc, table_name="us_pdsi_state")
