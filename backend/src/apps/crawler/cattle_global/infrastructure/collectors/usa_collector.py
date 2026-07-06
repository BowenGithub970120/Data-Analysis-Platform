"""USA 数据采集器。

数据来源：USDA NASS / ERS / AMS 公开数据。
采集方式：API 调用 → 解析 → 写入 cattle_global.db。

基类 BaseCollector 提供默认 collect() 和 _collect_table() 实现，
子类只需声明 source_name、source_type、_TABLES 即可。
"""

from __future__ import annotations

from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector


class USACollector(BaseCollector):
    """美国牛肉产业数据采集器。

    采集 USDA NASS 存栏量、屠宰量、产量，
    ERS 进出口、价格，AMS 市场报告等数据。
    """

    source_name: str = "usa"
    source_type: DataSourceType = DataSourceType.API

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
        "usda_dairy_cheese_per_capita",
        "usda_dairy_cows_state",
        "usda_dairy_fat_allocation",
        "usda_dairy_fluid_sales",
        "usda_dairy_milk_prod",
        "usda_dairy_milk_supply",
        "usda_dairy_per_capita",
        "usda_dairy_product_supply",
        "usda_dairy_situation",
        "usda_dairy_soft_products",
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
    ]
