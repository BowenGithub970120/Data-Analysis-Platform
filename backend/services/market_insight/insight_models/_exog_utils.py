"""
外生变量列自动发现 — 供 ARIMAX/SARIMAX 模型共用。

将 _get_exog_columns 从 arimax.py / sarimax.py 提取为独立函数，
统一两个模型的匹配逻辑，避免代码重复。
"""

from __future__ import annotations

from typing import Any

import pandas as pd

# 所有可能的国别关键词（用于区分国别列 vs 全局列）
ALL_COUNTRY_KEYWORDS: set[str] = {
    "brazil",
    "argentina",
    "uruguay",
    "australia",
    "new_zealand",
    "new zealand",
    "usa",
    "united_states",
    "united states",
    "chile",
    "bolivia",
}


def get_exog_columns(
    monthly_df: pd.DataFrame,
    target_col: str,
    runtime_config: dict[str, Any],
) -> list[str]:
    """根据目标列自动匹配外生变量列。

    策略：
    1. 如果 runtime_config 指定了 selected_feature_columns，直接使用
    2. total_import / other_countries 无国别特征，不使用外生变量
    3. 匹配所有包含目标国别关键词的数值列（不设覆盖率下限）
    4. 如果国别相关列不够，回退到不含任何国别关键词的纯全局列

    Args:
        monthly_df: 月度数据集
        target_col: 目标列名
        runtime_config: 运行时配置（可能含 selected_feature_columns）

    Returns:
        外生变量列名列表
    """
    # 无国别特征的目标列不使用外生变量
    if target_col in ("total_import", "other_countries"):
        return []

    # 手动指定列优先
    selected = runtime_config.get("selected_feature_columns", [])
    if selected:
        return [c for c in selected if c in monthly_df.columns and c != target_col]

    # 需要跳过的列名前缀和子串
    skip_prefixes = ("date", "month", "year")
    # P1: 排除前瞻性预报列（含有未来月份信息，导致评估泄露）
    # 用 in 而非 endswith，因为 shipment_forecast_next_brazil 后缀是 _brazil
    skip_substrings = ("_forecast_next", "_forecast_phase_next")

    # 目标列的国别关键词
    country_keywords = {target_col.lower()}
    _ALIAS_MAP: dict[str, list[str]] = {
        "new_zealand": ["new_zealand", "new zealand"],
        "usa": ["usa", "united_states", "united states"],
    }
    for alias in _ALIAS_MAP.get(target_col.lower(), []):
        country_keywords.add(alias)

    country_related: list[str] = []
    pure_global: list[str] = []

    for col in monthly_df.columns:
        if col == target_col:
            continue
        if any(str(col).lower().startswith(p) for p in skip_prefixes):
            continue
        if any(s in str(col).lower() for s in skip_substrings):
            continue
        if not pd.api.types.is_numeric_dtype(monthly_df[col]):
            continue
        # 移除覆盖率硬门槛 — 只要有任何非空数据就纳入候选
        if monthly_df[col].notna().sum() == 0:
            continue

        col_lower = str(col).lower()
        is_target_country = any(kw in col_lower for kw in country_keywords)
        is_any_country = any(kw in col_lower for kw in ALL_COUNTRY_KEYWORDS)

        if is_target_country:
            country_related.append(str(col))
        elif not is_any_country:
            # 纯全局列：不含任何国别关键词
            pure_global.append(str(col))

    if country_related:
        return country_related

    # 保底：无国别相关列时，只用纯全局列（最多 6 个）
    return pure_global[:6]
