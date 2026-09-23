"""CICFI Collector —— 中国进口集装箱运价指数。

继承 cattle_global BaseCollector，调用 cicfi_adapter 获取外部数据。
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


class CicfiCollector(BaseCollector):
    """CICFI（中国进口集装箱运价指数）采集器。

    从上海航运交易所网站采集进口集装箱运价指数数据，
    覆盖南美、澳新、美西、美东四条核心航线。
    """

    source_name: str = "cicfi"
    source_type: DataSourceType = DataSourceType.WEB_SCRAPE

    _TABLES: list[str] = [
        "shipping_prices",
    ]

    @property
    def _source_db_path(self) -> str:
        """CICFI 使用独立的 shipping_freight.db。"""
        return str(settings.DB_PATH_SHIPPING_FREIGHT)

    @property
    def _incremental_column(self) -> str:
        """shipping_prices 使用 price_date 作为增量列。"""
        return "price_date"

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 SSE 拉取 CICFI 运价数据并写入 shipping_freight.db。"""
        from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter import fetch_cicfi

        try:
            result = await fetch_cicfi(self._source_db_path)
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
            logger.exception("[CICFI] _fetch_external 失败: %s", exc)
            return FetchResult(
                source_name=self.source_name,
                table_name="shipping_prices",
                rows_inserted=0,
                rows_errors=1,
                success=False,
            )
