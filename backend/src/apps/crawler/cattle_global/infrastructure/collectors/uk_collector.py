"""UK 数据采集器。

数据来源：UK Government / AHDB / DEFRA 公开数据。
采集方式：API → 源 DB → 增量同步到目标 DB。

当前状态：UK 数据源 API 暂未确定，使用 not_implemented 占位。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class UKCollector(BaseCollector):
    """英国牛肉产业数据采集器。

    采集 AHDB / DEFRA 屠宰量、存栏量、进出口、价格数据等。

    注意：UK 数据源 API 暂未确定，_fetch_external 返回空 FetchResult。
    """

    source_name: str = "uk"
    source_type: DataSourceType = DataSourceType.API

    _TABLES: list[str] = []

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """UK 数据源 API 暂未确定，返回空结果。

        TODO: 确定 AHDB / DEFRA API 端点后实现实际采集逻辑。
        """
        logger.warning(
            "UKCollector: API not yet implemented, returning empty FetchResult (full_refresh=%s)",
            full_refresh,
        )
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=0,
            success=True,
        )
