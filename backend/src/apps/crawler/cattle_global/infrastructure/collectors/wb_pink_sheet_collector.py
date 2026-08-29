"""World Bank Pink Sheet 数据采集器。

数据来源：World Bank Commodity Markets Outlook (Pink Sheet)
采集方式：XLSX 下载 → 解析 → 写入 cattle_climate.db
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


class WBPinkSheetCollector(BaseCollector):
    """World Bank Pink Sheet 大宗商品价格采集器。

    从 World Bank 下载月度大宗商品价格 XLSX，
    提取牛肉产业链相关商品价格（活牛/牛肉/玉米/大豆/原油等），
    写入 cattle_climate.db。
    """

    source_name: str = "wb_pink_sheet"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:5"

    _TABLES: list[str] = [
        "wb_pink_sheet",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 World Bank 下载 Pink Sheet XLSX 并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.wb_pink_sheet import (
            fetch_wb_pink_sheet,
        )

        try:
            result: dict[str, int] = await fetch_wb_pink_sheet(self._source_db_path, full_refresh=full_refresh)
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
                table_name="wb_pink_sheet",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("WB Pink Sheet fetch failed: %s", e)
            return self._error_result(e, table_name="wb_pink_sheet")
