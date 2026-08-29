"""USA 数据采集器。

数据来源：USDA NASS / ERS / AMS 公开数据。
采集方式：USDA ZIP 下载 → 源 DB → 增量同步到目标 DB。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import (
    BaseCollector,
    evaluate_fetch_success,
)

logger = logging.getLogger(__name__)


class USACollector(BaseCollector):
    """美国牛肉产业数据采集器。

    采集 USDA NASS 存栏量、屠宰量、产量，
    ERS 进出口、价格，AMS 市场报告等数据。
    """

    source_name: str = "usa"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "nass_cattle_data",
        "usda_cattle_all_inventory",
        "usda_cattle_calf_crop",
        "usda_cattle_cows",
        "usda_cattle_feeding",
        "usda_cattle_heifers",
        "usda_cattle_inshipments",
        "usda_cattle_inventory",
        "usda_cattle_marketings",
        "usda_cattle_operations",
        "usda_cattle_steers",
        "usda_dairy_annual",
        "usda_dairy_cows_state",
        "usda_dairy_milk_prod",
        "usda_dairy_milk_supply",
        "usda_dairy_product_supply",
        "usda_dairy_situation",
        "usda_feeder_supply",
        "usda_heifers_herd",
        "usda_livestock_prices",
        "usda_livestock_slaughter",
        "usda_meat_stats",
        "usda_meat_supply",
        "usda_slaughter_avg_dressed_weight",
        "usda_slaughter_avg_live_weight",
        "usda_slaughter_calves_commercial",
        "usda_slaughter_cattle_commercial",
        "usda_slaughter_cattle_fi",
        "usda_slaughter_hogs_fi",
        "usda_slaughter_pct_change",
        "usda_slaughter_red_meat_comm",
        "usda_slaughter_red_meat_prod",
        "usda_slaughter_red_meat_prod_state",
        "usda_slaughter_sheep_fi",
        "usda_weekly_meat_production",
        "usda_wholesale_prices",
        "exchange_rate",  # 由 exchange_rate_sync.py 从 market_prices.db 同步
    ]
    # NOTE: Dropped stale tables:
    # usda_dairy_cheese_per_capita (1995-2024), usda_dairy_fat_allocation (2000-2024),
    # usda_dairy_fluid_sales (1975-2024), usda_dairy_per_capita (1975-2024),
    # usda_dairy_soft_products (1975-2024)

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 USDA NASS 下载 ZIP 数据。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usa_adapter import fetch_usa

        try:
            result = await fetch_usa(self._source_db_path, full_refresh=full_refresh)

            # 同步汇率：从 market_prices.db 同步 USD/CNY 年度汇率到 cattle_usa.db
            # 解决 usda_market_price_db.py 价格转换兜底 6.5 的问题
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.adapters.exchange_rate_sync import (
                    sync_exchange_rates,
                )

                rate_result = sync_exchange_rates(self._source_db_path)
                if rate_result["synced"] > 0:
                    logger.info("Exchange rate sync: %d years synced", rate_result["synced"])
            except Exception as rate_exc:
                logger.warning("Exchange rate sync failed (non-blocking): %s", rate_exc)

            _success, _success_msg = evaluate_fetch_success(
                inserted=result.get("inserted", 0),
                skipped=result.get("skipped", 0),
                errors=result.get("errors", 0),
                full_refresh=full_refresh,
                is_first_fetch=self._is_first_fetch(),
                source_name=self.source_name,
            )
            return FetchResult(
                source_name=self.source_name,
                table_name="external",
                rows_inserted=result["inserted"],
                rows_skipped=result["skipped"],
                rows_errors=result["errors"],
                success=_success,
                error_message=_success_msg,
            )
        except Exception as e:
            logger.exception("USDA fetch failed: %s", e)
            return self._error_result(e, table_name="external")
