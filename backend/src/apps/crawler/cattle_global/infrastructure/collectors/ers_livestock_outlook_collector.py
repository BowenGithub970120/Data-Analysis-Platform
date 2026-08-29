"""ERS Livestock Outlook 数据采集器。

数据来源：USDA ERS Livestock, Dairy, and Poultry Outlook (PDF)。
采集方式：HTTP PDF 下载 → 文本解析 → 写入源 DB（cattle_usa.db）。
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


class ERSLivestockOutlookCollector(BaseCollector):
    """USDA ERS Livestock, Dairy, and Poultry Outlook 数据采集器。

    从 ERS 公开 PDF 拉取牛肉产量、消费、出口、进口预测数据，
    写入 cattle_usa.db（与 USA 共用 DB）。
    """

    source_name: str = "ers_livestock_outlook"
    source_type: DataSourceType = DataSourceType.PDF_DOWNLOAD
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "ers_livestock_outlook",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA ERS Livestock Outlook PDF 拉取数据并写入源 DB。

        Args:
            full_refresh: 是否全量刷新

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.ers_livestock_outlook_adapter import (
            fetch_ers_livestock_outlook,
        )

        try:
            result: dict[str, int] = await fetch_ers_livestock_outlook(self._source_db_path, full_refresh=full_refresh)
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
            logger.exception("ERS Livestock Outlook fetch failed: %s", e)
            return self._error_result(e, table_name="external")
