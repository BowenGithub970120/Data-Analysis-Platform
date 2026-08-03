"""Brazil 数据采集器。

数据来源：巴西 IBGE / COMEX STAT / CEPEA 公开数据。
采集方式：SECEX REST API → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)


class BrazilCollector(BaseCollector):
    """巴西牛肉产业数据采集器。

    采集 IBGE 屠宰量、存栏量、CEPEA 价格指数、
    COMEX STAT 出口数据等。
    """

    source_name: str = "brazil"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "daily"

    _TABLES: list[str] = [
        "b3_bgi_futures",
        "cepea_precos",
        "ibge_slaughter_monthly",
        "ibge_slaughter_state",
        "ipea_abate12_abpebo12",
        "ipea_abate12_abpebv12",
        "ipea_abate12_abpeno12",
        "ipea_abate12_abpeva12",
        "ipea_abate12_abqubo12",
        "ipea_abate12_abqubv12",
        "ipea_abate12_abquno12",
        "ipea_abate12_abquva12",
        "ipea_deral12_prbgo12",
        "ipea_ifs12_beefb12",
        "secex_trade",
        "b3_beef_stocks",
    ]

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 SECEX API + CEPEA + B3 + IBGE + IPEA 拉取巴西数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_cepea import (
            fetch_brazil_b3_futures,
            fetch_brazil_cepea,
        )
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_ibge import fetch_brazil_ibge
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_ipea import fetch_brazil_ipea
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import fetch_brazil_secex

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        # SECEX
        try:
            result = await fetch_brazil_secex(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("Brazil SECEX fetch failed: %s", e)
            total_errors += 1

        # CEPEA (活牛价格 + 饲料价格)
        try:
            result = await fetch_brazil_cepea(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("CEPEA fetch failed: %s", e)
            total_errors += 1

        # B3 活牛期货
        try:
            result = await fetch_brazil_b3_futures(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("B3 futures fetch failed: %s", e)
            total_errors += 1

        # IBGE (牛屠宰 + 猪屠宰)
        try:
            result = await fetch_brazil_ibge(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("IBGE fetch failed: %s", e)
            total_errors += 1

        # B3 牛肉上市企业股价
        try:
            from backend.src.apps.crawler.cattle_global.infrastructure.adapters.b3_beef_stocks_adapter import (
                fetch_b3_beef_stocks,
            )

            result = await fetch_b3_beef_stocks(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("B3 beef stocks fetch failed: %s", e)
            total_errors += 1

        # IPEA (价格/屠宰指数)
        try:
            result = await fetch_brazil_ipea(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("IPEA fetch failed: %s", e)
            total_errors += 1

        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=(total_errors == 0),
        )
