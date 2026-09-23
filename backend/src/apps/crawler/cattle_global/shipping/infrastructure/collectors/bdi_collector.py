"""BDI Collector —— 波罗的海干散货运价指数。

继承 cattle_global BaseCollector，调用 bdi_adapter 获取外部数据。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)


class BdiCollector(BaseCollector):
    """BDI（波罗的海干散货运价指数）采集器。

    从 stockq.org 获取波罗的海干散货运价指数数据，
    覆盖 BDI / BCI / BPI / BSI / BHSI 五条指数。
    """

    source_name: str = "bdi"
    source_type: DataSourceType = DataSourceType.WEB_SCRAPE

    _TABLES: list[str] = [
        "shipping_prices",
    ]

    @property
    def _source_db_path(self) -> str:
        """BDI 使用独立的 shipping_freight.db。"""
        return str(settings.DB_PATH_SHIPPING_FREIGHT)

    @property
    def _incremental_column(self) -> str:
        """shipping_prices 使用 price_date 作为增量列。"""
        return "price_date"

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 stockq.org 拉取 BDI 指数数据并写入 shipping_freight.db。"""
        from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter import fetch_bdi

        try:
            result = await fetch_bdi(self._source_db_path)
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
                table_name="shipping_prices",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as exc:
            logger.exception("[BDI] _fetch_external 失败: %s", exc)
            return FetchResult(
                source_name=self.source_name,
                table_name="shipping_prices",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
