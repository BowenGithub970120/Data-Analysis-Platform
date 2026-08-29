"""AMS LMR 数据采集器。

数据来源：USDA AMS Livestock Mandatory Reporting (LMR)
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


class AMSLMRCollector(BaseCollector):
    """USDA AMS LMR 强制报告采集器。

    从 USDA AMS LMPRS API 拉取活牛和箱装牛肉价格数据，
    写入 cattle_usa.db（与 MARS/USA 共用 DB）。
    """

    source_name: str = "ams_lmr"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "daily"

    _TABLES: list[str] = [
        "ams_lmr_cattle_prices",
        "ams_lmr_boxed_beef",
        "usda_lmprs_prices",  # 映射表，供 usda_market_price_db.py 查询层使用
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA AMS LMR API 拉取数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_ams_lmr import (
            fetch_ams_lmr,
        )

        try:
            result: dict[str, int] = await fetch_ams_lmr(self._source_db_path, full_refresh=full_refresh)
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
            logger.exception("AMS LMR fetch failed: %s", e)
            return self._error_result(e, table_name="external")
