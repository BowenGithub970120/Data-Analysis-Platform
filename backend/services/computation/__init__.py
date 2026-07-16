"""
数据计算模块
包含所有客户、钻取相关的计算逻辑
"""

# 客户数据计算
from .customer_data_computation import calculate_customer_stats, get_province_statistics, get_total_company_count

__all__ = [
    # 客户数据计算
    "get_province_statistics",
    "get_total_company_count",
    "calculate_customer_stats",
]
