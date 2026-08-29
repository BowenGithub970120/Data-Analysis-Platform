"""GrainFuturesCollector — 谷物期货采集器。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class GrainFuturesCollector(BaseCollector):
    """谷物期货采集器（CBOT 玉米/大豆/小麦连续合约）。

    数据源：yfinance (Yahoo Finance)
    采集方式：yfinance API → DataFrame → 写入 cattle_climate.db
    输出表：grain_futures (date, symbol, OHLC, volume)
    频率：日度
    """

    source_name: str = "grain_futures"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "daily"

    _TABLES: list[str] = ["grain_futures"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 yfinance 拉取谷物期货数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.grain_futures_adapter import (
            fetch_grain_futures,
        )

        try:
            result = await fetch_grain_futures(self._source_db_path, full_refresh=full_refresh)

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
                table_name="grain_futures",
                rows_inserted=result.get("inserted", 0),
                rows_skipped=result.get("skipped", 0),
                rows_errors=result.get("errors", 0),
                success=_success,
                error_message=_success_msg,
            )
        except Exception as exc:
            logger.exception("GrainFuturesCollector: %s", exc)
            return self._error_result(exc, table_name="grain_futures")
