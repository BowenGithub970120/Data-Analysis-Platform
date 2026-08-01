"""UK 数据采集器。数据来源：Defra / AHDB（已内置在 cattle_uk.db，无需在线抓取）。"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class UKCollector(BaseCollector):
    source_name: str = "uk"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:15"
    _TABLES: list[str] = ["uk_deadweight_prices", "uk_slaughterings", "uk_retail_prices"]
