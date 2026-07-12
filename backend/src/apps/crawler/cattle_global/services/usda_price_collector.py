"""USDA AMS LMPRS 价格数据采集器。

从 USDA Agricultural Marketing Service 的 Livestock Mandatory Price Reporting
System (LMPRS) 拉取活牛/箱装牛肉/分割部位价格数据，写入 cattle_usa.db。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.db.usda_market_price_db import (
    USDAMarketPriceDB,
)

logger = logging.getLogger(__name__)

# ━━━ 常量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_USDA_API_BASE = "https://mymarketnews.ams.usda.gov"

# LMPRS 报告的 slug 名称 → 显示名称映射
_REPORT_SLUG_MAP: dict[str, str] = {
    "slaughter-cattle": "活牛价格",
    "boxed-beef-cutout": "箱装牛肉",
    "cutter-canner-cow-beef": "分割部位",
}

# 默认采集的报告类型
_DEFAULT_REPORT_TYPES: list[str] = [
    "Slaughter Steers",
    "Slaughter Heifers",
    "Slaughter Cows",
    "Choice Cutout",
    "Select Cutout",
    "Comprehensive Cutout",
    "Chuck",
    "Round",
    "Loin",
    "Rib",
]

# ━━━ 采集器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class USDAPriceCollector:
    """USDA 市场价格数据采集器。

    从 USDA AMS LMPRS API 拉取价格数据，写入 cattle_usa.db 的
    usda_lmprs_prices 表。
    """

    def __init__(self, db_path: Path | None = None) -> None:
        """初始化采集器。

        Args:
            db_path: cattle_usa.db 路径，None 时使用 settings.DB_PATH_USA
        """
        self._db_path = db_path or settings.DB_PATH_USA
        self._db = USDAMarketPriceDB(self._db_path)

    def collect(
        self,
        start_year: int = 2010,
        end_year: int = 2024,
        report_types: list[str] | None = None,
    ) -> dict[str, int]:
        """采集 USDA 市场价格数据。

        Args:
            start_year: 起始年份
            end_year: 结束年份
            report_types: 要采集的报告类型，None 表示全部

        Returns:
            {report_type: inserted_count} 各类型插入行数
        """
        types = report_types or _DEFAULT_REPORT_TYPES
        logger.info(
            "Starting USDA market price collection: %d-%d, %d report types",
            start_year,
            end_year,
            len(types),
        )

        inserted: dict[str, int] = {}

        for report_type in types:
            try:
                count = self._collect_report_type(report_type, start_year, end_year)
                inserted[report_type] = count
                logger.info("  %s: %d records", report_type, count)
            except Exception as exc:
                logger.warning("  %s: FAILED — %s", report_type, exc)
                inserted[report_type] = 0

        total = sum(inserted.values())
        logger.info(
            "USDA collection complete: %d total records across %d types",
            total,
            len(types),
        )
        return inserted

    def _collect_report_type(
        self,
        report_type: str,
        start_year: int,
        end_year: int,
    ) -> int:
        """采集单个 report_type 的数据。

        当前为 stub 实现——实际 USDA AMS API 需要认证和更复杂的解析逻辑。
        该 stub 确保数据库表结构可用，后续可接入真实 API。
        """
        # TODO: 接入 USDA AMS LMPRS API 真实数据拉取
        # API 端点: {_USDA_API_BASE}/api/v1/reports
        # 需要处理 JSON 响应中的 prices 数组
        logger.debug("Stub collect for %s (%d-%d)", report_type, start_year, end_year)
        return 0  # stub: 无数据写入

    def _upsert_price(
        self,
        conn: sqlite3.Connection,
        report_type: str,
        begin_date: str,
        end_date: str,
        price_dollars_per_cwt: float,
    ) -> None:
        """插入或更新一条价格记录。

        Args:
            conn: SQLite 连接
            report_type: 报告类型
            begin_date: 报告起始日期 (YYYY-MM-DD)
            end_date: 报告结束日期 (YYYY-MM-DD)
            price_dollars_per_cwt: 美元/英担价格
        """
        conn.execute(
            """
            INSERT INTO usda_lmprs_prices
                (report_type, report_begin_date, report_end_date, price_dollars_per_cwt)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (report_type, report_begin_date)
            DO UPDATE SET
                report_end_date = excluded.report_end_date,
                price_dollars_per_cwt = excluded.price_dollars_per_cwt
            """,
            (report_type, begin_date, end_date, price_dollars_per_cwt),
        )
