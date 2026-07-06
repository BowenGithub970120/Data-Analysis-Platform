"""Canada 数据采集器。

数据来源：Statistics Canada / AAFC 公开数据。
采集方式：CSV 下载 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class CanadaCollector(BaseCollector):
    """加拿大牛肉产业数据采集器。

    采集 Statistics Canada 存栏量、屠宰量、进出口数据，
    以及 AAFC 价格和市场报告等。
    """

    source_name: str = "canada"
    source_type: DataSourceType = DataSourceType.CSV_DOWNLOAD

    _TABLES: list[str] = [
        "statcan_cattle_inventory",
        "statcan_cattle_supply_disp",
        "statcan_crop_acreage",
        "statcan_farm_operators",
        "statcan_farm_product_prices",
        "statcan_frozen_meat_stocks",
        "statcan_grain_supply",
        "statcan_greenhouse_ops",
        "statcan_greenhouse_plants",
        "statcan_hog_carcass_grades",
        "statcan_hog_farm_count",
        "statcan_hog_stats",
        "statcan_household_income",
        "statcan_imported_meat_stocks",
        "statcan_livestock_farm_output",
        "statcan_livestock_value_per_head",
        "statcan_seed_crush",
        "statcan_sheep_supply_disp",
    ]
