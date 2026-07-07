"""OWID 数据采集器 (DEPRECATED)。

OWID (Our World in Data) 数据源已停止使用：
- OWID CSV URL 已变更 (404)，数据停滞在 2023-2024
- _fetch_external 直接返回空结果，不再执行任何外部请求

此文件保留仅为兼容旧引用，不再实际采集数据。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class OWIDCollector(BaseCollector):
    """OWID 全球数据采集器 (DEPRECATED)。

    OWID 数据源已废弃，不再采集数据。
    """

    source_name: str = "owid"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        # All OWID tables dropped — OWID CSV URLs changed (404), data stale at 2023-2024.
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """OWID 数据源已废弃，直接返回空结果。"""
        logger.debug("OWID: data source deprecated, skipping external fetch")
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=0,
            success=True,
        )
