"""Europe 数据采集器。

数据来源：Eurostat / EU Commission 公开数据。
采集方式：Eurostat SDMX-JSON API → 源 DB → 增量同步到目标 DB。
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


class EuropeCollector(BaseCollector):
    """欧洲牛肉产业数据采集器。

    采集 Eurostat 屠宰量、存栏量、进出口、价格数据等。
    """

    source_name: str = "europe"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "monthly:15"

    _TABLES: list[str] = [
        "euro_meat_prod",
        "euro_milk",
        "euro_slaughter",
        "euro_price_idx",
        "euro_crop_price",
        "euro_meat_balance",
        "euro_fatprot",  # v2.4 补入: 乳脂/蛋白含量 (adapter 一直在采集，collector 遗漏声明)
        "euro_milk_price",  # v2.4 补入: 牛奶价格 (adapter 一直在采集，collector 遗漏声明)
        "euro_cattle_herds_v2",  # v2 对齐前端 extractors + data-cleaner
        "comext_beef_trade",  # 食品大类贸易（SITC fallback，诚实标注为食品）
        "euro_beef_trade",  # v2.5 真实牛肉贸易（DS-045409 CN8 0201/0202/0206/1502，独立单源）
    ]
    # NOTE: v2.1 新增表: euro_price_idx (牛肉价格指数), euro_crop_price (饲料原料价格)
    # NOTE: v2.3 补入: comext_beef_trade (EU COMEXT 牛肉贸易，原 _fetch_external 已拉取但未列 _TABLES)
    # NOTE: v2.4 补入: euro_fatprot, euro_milk_price (adapter eurostat_agri.py:161-162 一直在采集，此前被错误归类为 Dropped)
    # NOTE: Dropped tables (dimension tables not needed, stale data, or adapter not implemented):
    # euro_animal_dim, euro_cattle_herds (v1, 已被 v2 取代并从数据库删除), euro_dairy_dim,
    # euro_geo_dim, euro_meat_dim, euro_pig_herds

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 Eurostat API 拉取农业 + Comext + 牛群数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_agri import fetch_eurostat_agri
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_comext import (
            fetch_eurostat_comext,
            fetch_eurostat_comext_beef,
        )
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_herds import (
            fetch_eurostat_herds,
        )

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        # Agri
        try:
            result = await fetch_eurostat_agri(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("Eurostat Agri fetch failed: %s", e)
            total_errors += 1

        # Comext (food trade — SITC fallback, honestly labelled as food)
        try:
            result = await fetch_eurostat_comext(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("Eurostat Comext (food) fetch failed: %s", e)
            total_errors += 1

        # Comext (real beef trade — DS-045409 CN8, independent single-source table)
        try:
            result = await fetch_eurostat_comext_beef(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("Eurostat Comext (beef) fetch failed: %s", e)
            total_errors += 1

        # Herds
        try:
            result = await fetch_eurostat_herds(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("Eurostat Herds fetch failed: %s", e)
            total_errors += 1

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
