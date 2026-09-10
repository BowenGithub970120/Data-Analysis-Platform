"""Mexico 数据采集器。数据来源：SENASICA / SIAP。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class MexicoCollector(BaseCollector):
    source_name: str = "mexico"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:15"
    _TABLES: list[str] = ["mexico_slaughter", "mexico_exports"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.mexico_senasica import fetch_mexico

        try:
            result = await fetch_mexico(self._source_db_path, full_refresh=full_refresh)
            # 数据真实性红线（2026-08-27）：本土源空转（无数据表可写）必须如实报失败。
            if result.get("success") is False:
                return FetchResult(
                    source_name=self.source_name,
                    table_name="external",
                    rows_inserted=0,
                    rows_skipped=result.get("skipped", 0),
                    rows_errors=0,
                    success=False,
                    error_message=result.get("error_message")
                    or "本土源无数据抽取路径（_COMTRADE_SNAPSHOT_ENABLED=False），0 行",
                )
            _success, _success_msg = evaluate_fetch_success(
                inserted=result.get("inserted", 0),
                skipped=result.get("skipped", 0),
                errors=result.get("errors", 0),
                updated=result.get("updated", 0),
                full_refresh=full_refresh,
                is_first_fetch=self._is_first_fetch(),
                source_name=self.source_name,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_updated=result["updated"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("Mexico fetch failed: %s", e)
            return self._error_result(e, table_name="external")
