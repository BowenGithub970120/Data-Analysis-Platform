"""
因子预处理 — 标准化

来源: panda_factor/analysis/factor_func.py
"""

import numpy as np
import pandas as pd


def z_score(
    df: pd.DataFrame,
    factor_list: list[str],
) -> pd.DataFrame:
    """Z-score 标准化 (按截面)

    每个截面 (日期) 独立标准化: (x - mean) / std
    若截面 std == 0 则置为 NaN。

    Args:
        df: 含因子列的 DataFrame
        factor_list: 要标准化的因子列名列表
    """
    group_key = "date" if "date" in df.columns else None

    if group_key:

        def process_group(group, **_kwargs):
            for f in factor_list:
                factor = group[f]
                std = factor.std()
                if std != 0:
                    group[f] = (factor - factor.mean()) / std
                else:
                    group[f] = np.nan
            return group

        return df.groupby(group_key, group_keys=False).apply(process_group, include_groups=False)
    else:
        for f in factor_list:
            factor = df[f]
            std = factor.std()
            if std != 0:
                df[f] = (factor - factor.mean()) / std
            else:
                df[f] = np.nan
        return df
