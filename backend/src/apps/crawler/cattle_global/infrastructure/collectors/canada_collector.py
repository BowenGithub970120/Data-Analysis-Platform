"""Canada 数据采集器。

数据来源：Statistics Canada 公开数据。
采集方式：StatCan CSV 下载 → 源 DB → 增量同步到目标 DB。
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


class CanadaCollector(BaseCollector):
    """加拿大牛肉产业数据采集器。

    采集 Statistics Canada 存栏量、屠宰量、进出口数据等。
    """

    source_name: str = "canada"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD
    _update_frequency: str = "monthly:15"

    # StatCan 表用 REF_DATE 作为日期列（非默认 "date"）。
    # 修复：默认 "date" 在无 date 列的表上会被 SQLite 当字符串字面量返回，
    # 导致 checkpoint last_key 写成 'date'、FUTURE DATE 误报。
    @property
    def _incremental_column(self) -> str:
        return "REF_DATE"

    # AAFC 屠宰表日期列不同：周度 end_dt / 月度 month
    _incremental_columns: dict[str, str] = {
        "canada_federal_slaughter_weekly": "end_dt",
        "canada_federal_slaughter_monthly": "month",
    }

    _TABLES: list[str] = [
        # 新适配器 (canada_adapter.fetch_canada) 写入的 cattle_* 表
        "cattle_inventory",
        "cattle_supply_disp",
        "cattle_farm_meat_prod",
        "livestock_value_head",
        "farm_prices",
        "frozen_meat_stocks",
        # NOTE: 2026-09-03 移除 "cattle_supply_balance" —— PID 32100020 实为
        # 「农场经营者按农场类型×出生国」(2016 农业-人口链接普查, ARCHIVED, UOM=Farm operators 人数)，
        # 与牛供需无关；牛供需由 cattle_supply_disp (PID 32100139) 覆盖。表已从 DB DROP。
        "cattle_beef_trade",
        # AAFC 联邦屠宰 (canada_slaughter_adapter.fetch_slaughter_csv)
        "canada_federal_slaughter_weekly",
        "canada_federal_slaughter_monthly",
    ]
    # NOTE: 2026-09-02 合并——原 statcan_cattle_inventory / statcan_cattle_supply_disp /
    # statcan_livestock_value_per_head / statcan_farm_product_prices 已由上面 cattle_* / farm_prices
    # 严格超集取代并 DROP（见数据真实性红线审计）。
    # statcan_crop_acreage / statcan_seed_crush / statcan_hog_carcass_grades /
    # statcan_hog_stats / statcan_sheep_supply_disp 为无新等价表的遗留表，已无活跃采集器写入，
    # 仅作为只读遗留数据保留（前端 crop/seed 图表仍消费前两者）。
    # NOTE: 2026-07-09 清理：删除 statcan_greenhouse_ops / statcan_greenhouse_plants
    # 原因：花卉/盆栽产业统计与肉牛产业链零关系，纯噪声数据
    # NOTE: Dropped stale/duplicate tables:
    # statcan_farm_operators (2016 only), statcan_grain_supply (1933-1978),
    # statcan_hog_farm_count (2007-2018), statcan_household_income (2016 only),
    # statcan_frozen_meat_stocks/imported_meat_stocks (to 2024),
    # statcan_livestock_farm_output (1920-2024)

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:
        """从 StatCan 下载数据并写入源 DB。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.canada_adapter import (
            fetch_canada,
        )

        total_inserted = 0
        total_skipped = 0
        total_errors = 0

        # StatCan
        try:
            result = await fetch_canada(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted"]
            total_skipped += result["skipped"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("StatCan fetch failed: %s", e)
            total_errors += 1

        # AAFC Slaughter (公开 HTTP，无需 VPN)
        try:
            from backend.src.apps.crawler.cattle_global.infrastructure.adapters.canada_slaughter_adapter import (
                fetch_slaughter_csv,
            )

            result = await fetch_slaughter_csv(self._source_db_path, full_refresh=full_refresh)
            total_inserted += result["inserted_weekly"] + result["inserted_monthly"]
            total_errors += result["errors"]
        except Exception as e:
            logger.exception("AAFC Slaughter fetch failed: %s", e)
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
