"""
因子预处理 — 极值处理

来源: panda_factor/analysis/factor_func.py
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def ext_out_3std(
    df: pd.DataFrame,
    factor_name: str,
    noise_std: float = 1e-10,
) -> pd.DataFrame:
    """3-sigma 极值处理 + 微小噪声确保唯一分箱边界

    按日期截面处理：每截面独立计算均值±3倍标准差边界, clip 超出部分。

    Args:
        df: 含 factor_name 列的 DataFrame, 需有 date 列或 date level index
        factor_name: 要处理的因子列名
        noise_std: 噪声标准差, 默认 1e-10
    """
    if "date" in df.index.names:
        # MultiIndex 情况
        def process_group(group, **_kwargs):
            factor = group[factor_name].copy()
            noise = np.random.normal(0, noise_std, size=len(factor))
            factor = (factor + noise).astype(float)
            edge_up = factor.mean() + 3 * factor.std()
            edge_low = factor.mean() - 3 * factor.std()
            factor.clip(lower=edge_low, upper=edge_up, inplace=True)
            group[factor_name] = factor
            return group

        return df.groupby(level="date", group_keys=False).apply(process_group)
    elif "date" in df.columns:

        def process_group(group, **_kwargs):
            factor = group[factor_name].copy()
            noise = np.random.normal(0, noise_std, size=len(factor))
            factor = (factor + noise).astype(float)
            edge_up = factor.mean() + 3 * factor.std()
            edge_low = factor.mean() - 3 * factor.std()
            factor.clip(lower=edge_low, upper=edge_up, inplace=True)
            group[factor_name] = factor
            return group

        return df.groupby("date", group_keys=False).apply(process_group, include_groups=False)
    else:
        # 无分组, 全量处理
        factor = df[factor_name].copy()
        noise = np.random.normal(0, noise_std, size=len(factor))
        factor = (factor + noise).astype(float)
        edge_up = factor.mean() + 3 * factor.std()
        edge_low = factor.mean() - 3 * factor.std()
        factor.clip(lower=edge_low, upper=edge_up, inplace=True)
        df[factor_name] = factor
        return df


def ext_out_3std_list(
    df: pd.DataFrame,
    factor_list: list[str],
    noise_std: float = 1e-10,
) -> pd.DataFrame:
    """3-sigma 极值处理 (多因子)"""
    for f in factor_list:
        df = ext_out_3std(df, f, noise_std)
    return df


def ext_out_mad(
    df: pd.DataFrame,
    factor_list: list[str],
) -> pd.DataFrame:
    """MAD 绝对中位差极值处理

    按日期截面处理: median ± 3 * MAD 边界, clip 超出部分。
    """
    group_key = "date" if "date" in df.columns else None

    if group_key:

        def process_group(group, **_kwargs):
            for f in factor_list:
                factor = group[f]
                median = factor.median()
                mad = (factor - median).abs().median()
                edge_up = median + 3 * mad
                edge_low = median - 3 * mad
                factor.clip(lower=edge_low, upper=edge_up, inplace=True)
                group[f] = factor
            return group

        return df.groupby(group_key, group_keys=False).apply(process_group, include_groups=False)
    else:
        for f in factor_list:
            factor = df[f]
            median = factor.median()
            mad = (factor - median).abs().median()
            edge_up = median + 3 * mad
            edge_low = median - 3 * mad
            factor.clip(lower=edge_low, upper=edge_up, inplace=True)
            df[f] = factor
        return df
