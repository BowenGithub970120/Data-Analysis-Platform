"""
数据计算模块
包含所有库存、客户、钻取相关的计算逻辑
"""

# 库存数据计算
# 客户数据计算
from .customer_data_computation import calculate_customer_stats, get_province_statistics, get_total_company_count

# 数据钻取管理
from .drill_down_manager import (
    DIMENSION_CN_MAP,
    DRILL_DOWN_HIERARCHY,
    DrillDownManager,
    drill_down_inventory,
    get_top_level_summary,
)
from .inventory_data_computation import (
    AGE_RANGES,
    CONFIG,
    DATE_COLUMNS,
    FIELD_CORRESPONDENCE,
    FIELD_MAPPING,
    InventoryDataLoader,
    TransactionDataTransformer,
    calculate_inventory_by_age_ranges,
    calculate_turnover,
    calculate_weighted_inventory_age,
    get_inventory_summary,
)

# 库存数据展示
from .inventory_data_show import (
    calculate_daily_inventory_metrics,
    get_customer_inventory_by_date,
    get_inventory_dual_axis_data,
    get_inventory_snapshot_by_date,
    get_weighted_age_range_data_show,
    inventory_categorized_summary,
    inventory_turnover_data_show,
)

__all__ = [
    # 库存数据计算
    "InventoryDataLoader",
    "TransactionDataTransformer",
    "get_inventory_summary",
    "calculate_turnover",
    "calculate_weighted_inventory_age",
    "calculate_inventory_by_age_ranges",
    "CONFIG",
    "AGE_RANGES",
    "FIELD_MAPPING",
    "FIELD_CORRESPONDENCE",
    "DATE_COLUMNS",
    # 库存数据展示
    "calculate_daily_inventory_metrics",
    "get_inventory_dual_axis_data",
    "get_inventory_snapshot_by_date",
    "get_customer_inventory_by_date",
    "inventory_turnover_data_show",
    "get_weighted_age_range_data_show",
    "inventory_categorized_summary",
    # 客户数据计算
    "get_province_statistics",
    "get_total_company_count",
    "calculate_customer_stats",
    # 数据钻取管理
    "DrillDownManager",
    "drill_down_inventory",
    "get_top_level_summary",
    "DRILL_DOWN_HIERARCHY",
    "DIMENSION_CN_MAP",
]
