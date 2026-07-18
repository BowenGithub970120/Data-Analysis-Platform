"""WASDECollector — USDA WASDE 月度供需报告采集器。

数据源：USDA World Agricultural Supply and Demand Estimates (WASDE)。
通过 USDA ERS / FAS 公开 API 获取全球主要农产品供需预估数据。

输出表（cattle_climate.db）：
  wasde_data (date, commodity, metric, value, unit)
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class WasdeCollector(BaseCollector):
    """USDA WASDE 月度供需报告采集器。

    采集方式：USDA WASDE API → DataFrame → 写入 cattle_climate.db
    输出表：wasde_data
    频率：月度（每月 10-12 日发布）
    品种：玉米、大豆、豆粕、小麦
    """

    source_name: str = "wasde"
    source_type: DataSourceType = DataSourceType.API

    _TABLES: list[str] = ["wasde_data"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA WASDE API 拉取供需数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_wasde import (
            SUPPORTED_COMMODITIES,
            fetch_usda_wasde,
        )

        total_inserted = 0
        total_errors = 0

        for commodity in SUPPORTED_COMMODITIES:
            try:
                df = fetch_usda_wasde(commodity=commodity)
                if df.empty:
                    logger.warning("WASDE: no data for %s, skipping", commodity)
                    continue

                import sqlite3

                conn = sqlite3.connect(self._source_db_path)
                conn.execute("PRAGMA journal_mode=WAL")

                # 确保表存在
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS wasde_data (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        date TEXT NOT NULL,
                        commodity TEXT NOT NULL,
                        metric TEXT NOT NULL,
                        value REAL,
                        unit TEXT,
                        UNIQUE(date, commodity, metric)
                    )
                """)
                conn.commit()

                count = 0
                for _, row in df.iterrows():
                    try:
                        conn.execute(
                            """
                            INSERT INTO wasde_data (date, commodity, metric, value, unit)
                            VALUES (?, ?, ?, ?, ?)
                            ON CONFLICT(date, commodity, metric) DO UPDATE SET
                                value=excluded.value,
                                unit=excluded.unit
                            """,
                            (
                                row["date"],
                                row["commodity"],
                                row["metric"],
                                float(row["value"]) if row["value"] else None,
                                row.get("unit", ""),
                            ),
                        )
                        count += 1
                    except Exception as exc:
                        logger.debug("WASDE insert %s/%s: %s", commodity, row.get("date"), exc)

                conn.commit()
                conn.close()
                total_inserted += count
                logger.info("WASDE %s: %d rows", commodity, count)

            except Exception as exc:
                logger.error("WASDE %s failed: %s", commodity, exc)
                total_errors += 1

        return FetchResult(
            source_name=self.source_name,
            table_name="wasde_data",
            rows_inserted=total_inserted,
            rows_skipped=0,
            rows_errors=total_errors,
            success=(total_errors == 0),
        )
