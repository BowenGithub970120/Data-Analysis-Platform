"""UK (AHDB) 数据采集器。

数据来源：英国 AHDB (Agriculture and Horticulture Development Board)。
采集方式：XLSX 下载后解析导入。

T02: 完善 _TABLES 列表和 _fetch_external() 采集逻辑。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class UKCollector(BaseCollector):
    """英国 AHDB 牛肉产业数据采集器。

    采集 AHDB (Agriculture and Horticulture Development Board)
    公开发布的 Excel 文件，包括：
    - 死重价格（周度/月度/年度）
    - 屠宰头数 + 产量
    - 超市红肉零售价格

    T02: 完善采集逻辑，调用 uk_ahdb Adapter。
    """

    source_name: str = "uk"
    source_type: DataSourceType = DataSourceType.XLSX_DOWNLOAD

    _TABLES: list[str] = [
        "uk_deadweight_prices",
        "uk_slaughterings",
        "uk_retail_prices",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 AHDB Blob Storage 下载 Excel 文件并写入源 DB。

        调用 uk_ahdb Adapter 执行：
        1. 下载 5 个 AHDB Excel 文件
        2. openpyxl 解析各 sheet
        3. 数据清洗 + 标准化
        4. INSERT OR REPLACE 写入源 DB

        Args:
            full_refresh: 是否全量刷新（当前始终全量，因为 Excel 每次覆盖）

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uk_ahdb import fetch_uk_ahdb

        total_inserted = 0
        total_errors = 0

        try:
            result = await fetch_uk_ahdb(self._source_db_path)
            total_inserted += result.get("inserted", 0)
            total_errors += result.get("errors", 0)
        except Exception as e:
            logger.exception("AHDB fetch failed: %s", e)
            total_errors += 1

        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=0,
            rows_errors=total_errors,
            success=(total_errors == 0),
        )
