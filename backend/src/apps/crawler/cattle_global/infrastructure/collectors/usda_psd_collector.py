"""USDA FAS PS&D 数据采集器。

将 USDA FAS PS&D API 拉取的数据写入 cattle_usda_psd.db 源数据库,
供 API 端点通过 sqlite3 直连查询。

数据流:
  api.fas.usda.gov/api/psd/country
    → usda_psd_adapter.fetch_usda_psd_country()
    → usda_psd_country_data (SQLite)
    → /api/v1/cattle-global/global/balance (API endpoint)

无 API key 时,优雅降级(返回空 result + WARNING),不影响其他数据源。
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usda_psd import (
    TARGET_COUNTRIES,
    fetch_usda_psd_all_countries,
)
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class UsdaPsdCollector(BaseCollector):
    """USDA FAS PS&D 数据采集器。

    采集 7 国 × Beef and Veal 商品的多年供需数据,写入 cattle_usda_psd.db。
    表结构: usda_psd_country_data (country_code, market_year, attribute_id,
            attribute_name, value, unit, source, fetched_at)
    """

    source_name: str = "usda_psd"
    source_type: DataSourceType = DataSourceType.API

    _TABLES: list[str] = ["usda_psd_country_data"]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA FAS PS&D API 拉取 7 国 × Beef and Veal 数据,写入源 DB。

        Args:
            full_refresh: 是否全量刷新(忽略 checkpoint,保留接口以备将来增量)
                          当前实现无论 True/False 都全量拉取(API 限速低)

        Returns:
            FetchResult,失败时 success=False。
        """
        src_db = self._source_db_path
        import os as _os

        if not _os.path.exists(src_db):
            # 源 DB 不存在时,直接返回失败(BaseCollector 会跳过 checkpoint 流程)
            # 这是优雅降级的一部分,无 USDA_FAS_API_KEY 时不应失败整个 collect
            logger.warning(
                "USDA PSD: source DB not found at %s, skipping (caller should init DB first)",
                src_db,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                success=True,  # 视为成功,避免阻塞其他 collector
            )

        try:
            # 1. 拉取 7 国全部数据
            country_data = fetch_usda_psd_all_countries()

            # 2. 写入 SQLite
            conn = sqlite3.connect(src_db)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=OFF")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS usda_psd_country_data (
                    country_code TEXT,
                    market_year INTEGER,
                    attribute_id TEXT,
                    attribute_name TEXT,
                    value REAL,
                    unit TEXT,
                    source TEXT,
                    fetched_at TEXT,
                    PRIMARY KEY (country_code, market_year, attribute_name)
                )
            """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_psd_country_year ON usda_psd_country_data(country_code, market_year)"
            )

            total_inserted = 0
            total_skipped = 0
            fetched_at = datetime.now().isoformat(timespec="seconds")

            for iso, df in country_data.items():
                if df.empty:
                    logger.info("USDA PSD: no data for %s (skipped)", iso)
                    total_skipped += 1
                    continue

                country_name = TARGET_COUNTRIES.get(iso, iso)
                for _, row in df.iterrows():
                    try:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO usda_psd_country_data
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                str(row["country_code"]),
                                int(row["market_year"]),
                                str(row["attribute_id"]),
                                str(row["attribute_name"]),
                                float(row["value"]),
                                str(row["unit"]),
                                str(row["source"]),
                                fetched_at,
                            ),
                        )
                        total_inserted += 1
                    except (sqlite3.IntegrityError, ValueError, TypeError) as exc:
                        logger.debug("USDA PSD: insert skipped for %s/%s: %s", iso, row.get("market_year"), exc)
                        total_skipped += 1

                logger.info(
                    "USDA PSD: %s (%s) — %d rows written",
                    iso,
                    country_name,
                    len(df),
                )

            conn.commit()
            conn.close()

            logger.info(
                "USDA PSD fetch complete: countries=%d, inserted=%d, skipped=%d",
                len(country_data),
                total_inserted,
                total_skipped,
            )

            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=total_inserted,
                rows_skipped=total_skipped,
                success=True,
            )

        except Exception as exc:
            logger.exception("USDA PSD fetch failed: %s", exc)
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=0,
                success=False,
            )
