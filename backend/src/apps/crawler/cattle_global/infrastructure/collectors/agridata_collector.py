"""Agridata 数据采集器。

从 Agridata API（api.tech.ec.europa.eu/agrifood）采集欧盟牛肉和谷物价格数据。
继承 BaseCollector，source_name="agridata"。

P0 阶段：
- fetch_beef_prices() → agridata_beef_prices
- fetch_cereal_prices() → agridata_cereal_prices

P1 阶段（已激活）：
- fetch_pigmeat_prices() → agridata_pigmeat_prices
- fetch_sheep_prices() → agridata_sheep_prices
"""

from __future__ import annotations

import logging
import os

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

logger = logging.getLogger(__name__)


class AgridataCollector(BaseCollector):
    """Agridata API 数据采集器。

    从 Agridata API 采集欧盟牛肉/谷物/猪肉/羊肉价格数据。
    数据写入 cattle_europe.db（与 Eurostat 共用）。
    """

    source_name: str = "agridata"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "weekly:MON"

    _TABLES: list[str] = [
        "agridata_beef_prices",  # P0
        "agridata_cereal_prices",  # P0
        "agridata_pigmeat_prices",  # P1 预留
        "agridata_sheep_prices",  # P1 预留
        "agridata_dairy_prices",  # P2 乳制品价格（前端欧盟价格图依赖）
        "agridata_raw_milk_prices",  # P2 原奶价格（前端欧盟价格图依赖）
    ]

    # 增量列：使用 begin_date 作为 checkpoint 键
    @property
    def _incremental_column(self) -> str:
        return "begin_date"

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """依次调用 Adapter 方法拉取数据。

        P0 阶段只调用 fetch_beef_prices() + fetch_cereal_prices()。

        Args:
            full_refresh: 是否全量刷新

        Returns:
            FetchResult
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.agridata_adapter import (
            AgridataAdapter,
        )

        _load_env()
        proxy_url: str | None = os.environ.get("PROXY_HTTP") or os.environ.get("HTTP_PROXY") or None
        if proxy_url:
            logger.info("AgridataCollector: using proxy %s", proxy_url)
        client = HttpClient(delay=2.0, max_retries=5, timeout=900, proxy=proxy_url)
        adapter = AgridataAdapter(client)
        db_path: str = self._source_db_path

        total_inserted: int = 0
        total_skipped: int = 0
        total_errors: int = 0

        try:
            # ━━━ P0: 牛肉价格 ━━━
            logger.info("AgridataCollector: fetching beef prices...")
            try:
                result = await adapter.fetch_beef_prices(db_path, full_refresh=full_refresh)
                total_inserted += result["inserted"]
                total_skipped += result["skipped"]
                total_errors += result["errors"]
                logger.info(
                    "AgridataCollector: beef prices done — inserted=%d, skipped=%d, errors=%d",
                    result["inserted"],
                    result["skipped"],
                    result["errors"],
                )
            except Exception as e:
                logger.exception("AgridataCollector: beef prices fetch failed: %s", e)
                total_errors += 1

            # ━━━ P0: 谷物价格 ━━━
            logger.info("AgridataCollector: fetching cereal prices...")
            try:
                result = await adapter.fetch_cereal_prices(db_path, full_refresh=full_refresh)
                total_inserted += result["inserted"]
                total_skipped += result["skipped"]
                total_errors += result["errors"]
                logger.info(
                    "AgridataCollector: cereal prices done — inserted=%d, skipped=%d, errors=%d",
                    result["inserted"],
                    result["skipped"],
                    result["errors"],
                )
            except Exception as e:
                logger.exception("AgridataCollector: cereal prices fetch failed: %s", e)
                total_errors += 1

            # ━━━ P1: 猪肉价格 ━━━
            logger.info("AgridataCollector: fetching pigmeat prices...")
            try:
                result = await adapter.fetch_pigmeat_prices(db_path, full_refresh=full_refresh)
                total_inserted += result["inserted"]
                total_skipped += result["skipped"]
                total_errors += result["errors"]
                logger.info(
                    "AgridataCollector: pigmeat prices done — inserted=%d, skipped=%d, errors=%d",
                    result["inserted"],
                    result["skipped"],
                    result["errors"],
                )
            except Exception as e:
                logger.exception("AgridataCollector: pigmeat prices fetch failed: %s", e)
                total_errors += 1

            # ━━━ P1: 羊肉价格 ━━━
            logger.info("AgridataCollector: fetching sheep prices...")
            try:
                result = await adapter.fetch_sheep_prices(db_path, full_refresh=full_refresh)
                total_inserted += result["inserted"]
                total_skipped += result["skipped"]
                total_errors += result["errors"]
                logger.info(
                    "AgridataCollector: sheep prices done — inserted=%d, skipped=%d, errors=%d",
                    result["inserted"],
                    result["skipped"],
                    result["errors"],
                )
            except Exception as e:
                logger.exception("AgridataCollector: sheep prices fetch failed: %s", e)
                total_errors += 1

            # ━━━ P2: 乳制品价格（前端欧盟价格图依赖）━━━
            logger.info("AgridataCollector: fetching dairy prices...")
            try:
                result = await adapter.fetch_dairy_prices(db_path, full_refresh=full_refresh)
                total_inserted += result["inserted"]
                total_skipped += result["skipped"]
                total_errors += result["errors"]
                logger.info(
                    "AgridataCollector: dairy prices done — inserted=%d, skipped=%d, errors=%d",
                    result["inserted"],
                    result["skipped"],
                    result["errors"],
                )
            except Exception as e:
                logger.exception("AgridataCollector: dairy prices fetch failed: %s", e)
                total_errors += 1

            # ━━━ P2: 原奶价格（前端欧盟价格图依赖）━━━
            logger.info("AgridataCollector: fetching raw milk prices...")
            try:
                result = await adapter.fetch_raw_milk_prices(db_path, full_refresh=full_refresh)
                total_inserted += result["inserted"]
                total_skipped += result["skipped"]
                total_errors += result["errors"]
                logger.info(
                    "AgridataCollector: raw milk prices done — inserted=%d, skipped=%d, errors=%d",
                    result["inserted"],
                    result["skipped"],
                    result["errors"],
                )
            except Exception as e:
                logger.exception("AgridataCollector: raw milk prices fetch failed: %s", e)
                total_errors += 1

        finally:
            await client.close()

        _success, _success_msg = evaluate_fetch_success(
            inserted=total_inserted,
            skipped=total_skipped,
            errors=total_errors,
            full_refresh=full_refresh,
            is_first_fetch=self._is_first_fetch(),
            source_name=self.source_name,
        )
        return FetchResult(
            source_name=self.source_name,
            table_name="external",
            rows_inserted=total_inserted,
            rows_skipped=total_skipped,
            rows_errors=total_errors,
            success=_success,
            error_message=_success_msg,
        )
