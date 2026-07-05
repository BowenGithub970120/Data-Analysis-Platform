"""
Alpha101因子元数据
包含因子的公式、说明和解释
"""

from .metadata import ALPHA101_METADATA, ALPHA191_METADATA, ALL_FACTORS_METADATA


def get_factor_info(factor_name: str) -> dict:
    """
    获取因子信息

    Args:
        factor_name: 因子名称，如 'alpha001'

    Returns:
        dict: 因子信息字典，包含 name, formula, description, logic, category, author, icon
    """
    # 从所有因子元数据中查找
    info = ALL_FACTORS_METADATA.get(
        factor_name,
        {
            "name": factor_name,
            "formula": "暂无公式",
            "description": "暂无描述",
            "logic": "暂无逻辑说明",
            "category": "未分类",
            "author": "未知",
        },
    )

    # 如果没有icon，根据分类自动添加
    if "icon" not in info:
        category_icons = {
            "动量类": "📈",
            "量价类": "📊",
            "趋势类": "📉",
            "均值回归类": "🔄",
            "波动率类": "🌊",
            "成交量类": "[PKG]",
            "未分类": "📊",
        }
        info["icon"] = category_icons.get(info.get("category", "未分类"), "📊")

    return info


def list_all_factors() -> list:
    """列出所有可用的因子（包括Alpha101和Alpha191）"""
    return sorted(ALL_FACTORS_METADATA.keys())
