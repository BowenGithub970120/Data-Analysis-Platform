"""Comtrade 数据采集器。

数据来源：UN Comtrade 国际贸易数据库。
采集方式：UN Comtrade API v2 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging
import sqlite3

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class ComtradeCollector(BaseCollector):
    """UN Comtrade 贸易数据采集器。

    采集全球牛肉及相关产品的进出口贸易数据。
    HS 编码：0201（鲜/冷藏牛肉）、0202（冻牛肉）、
           0206（牛杂碎）、160250（牛肉制品）。
    """

    source_name: str = "comtrade"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "comtrade_trade",
        "comtrade_trade_by_partner",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 UN Comtrade API 拉取贸易数据并写入源 DB。

        采集成功后自动把权威 by-partner 数据投影到墨/巴拉圭/南非三国 exports 表，
        保证三国出口表与权威库 cattle_comtrade.db 同步（详见
        infrastructure/shared/comtrade_exports.py）。这样 comtrade 采集跑完，
        三国出口表即被刷新，不会读到过期的权威库快照。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
            fetch_comtrade,
            fetch_comtrade_by_partner,
        )

        try:
            result = await fetch_comtrade(self._source_db_path, full_refresh=full_refresh)
            # 刷新 3 国（M49: 484/600/710）的 by-partner 权威数据。
            # 只刷这 3 个 reporter（countries=），避免全量重采；
            # 确保后续投影读到的不是过期快照。失败不影响主流程（non-fatal）。
            try:
                await fetch_comtrade_by_partner(self._source_db_path, countries=[484, 600, 710])
            except Exception as e:  # noqa: BLE001
                logger.warning("Comtrade by-partner refresh (MX/PRY/ZAF) failed: %s", e)
            # 投影到三国 exports 表
            self._project_three_country_exports()
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=(result["errors"] == 0),
            )
        except Exception as e:
            logger.exception("Comtrade fetch failed: %s", e)
            return self._error_result(e, table_name="external")

    def _project_three_country_exports(self) -> None:
        """comtrade 采集成功后，把权威 by-partner 数据投影到三国 exports 表。

        投影目标：墨西哥(484)/巴拉圭(600)/南非(710)。
        失败不影响 comtrade 采集主流程（non-fatal，仅记日志）。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.comtrade_exports import (
            project_country_exports_from_comtrade,
        )

        specs = [
            (484, "mexico", "mexico_exports"),
            (600, "paraguay", "paraguay_exports"),
            (710, "south_africa", "south_africa_exports"),
        ]
        for m49, source_name, table in specs:
            db_path = settings.DB_PATHS.get(source_name)
            if not db_path:
                logger.warning("Comtrade 投影: 未找到 %s DB 路径，跳过", source_name)
                continue
            conn: sqlite3.Connection | None = None
            try:
                conn = sqlite3.connect(str(db_path), timeout=30)
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
                ins, skp, err = project_country_exports_from_comtrade(
                    reporter_m49=m49,
                    country_conn=conn,
                    comtrade_db_path=self._source_db_path,
                    table=table,
                    value_column="value_usd",
                )
                logger.info(
                    "Comtrade 投影 %s: inserted=%d, skipped=%d, errors=%d",
                    source_name,
                    ins,
                    skp,
                    err,
                )
            except Exception as e:  # noqa: BLE001
                logger.warning("Comtrade 投影 %s 失败: %s", source_name, e)
            finally:
                if conn is not None:
                    conn.close()
