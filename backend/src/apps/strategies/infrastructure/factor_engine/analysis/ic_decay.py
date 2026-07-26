"""
因子分析引擎 — IC 衰减分析

1-20 期滞后 IC / Rank IC

来源: panda_factor/analysis/factor.py start_backtest() 中 ic_lag 部分
      panda_factor/analysis/factor_func.py cal_pct_lag()
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def calc_pct_lag(
    df: pd.DataFrame,
    return_col: str = "1day_return",
    symbol_col: str = "symbol",
    max_lag: int = 20,
) -> pd.DataFrame:
    """计算 1-20 期滞后收益率

    Args:
        df: 含日收益列的 DataFrame
        return_col: 日收益列名
        symbol_col: 股票代码列名
        max_lag: 最大滞后期数

    Returns:
        df 增加 returns_lag1 ~ returns_lag{max_lag} 列
    """
    for i in range(1, max_lag + 1):
        df[f"returns_lag{i}"] = df.groupby(symbol_col)[return_col].transform(lambda x: x.shift(-i))
    return df


def calc_ic_decay(
    df: pd.DataFrame,
    factor_name: str,
    date_col: str = "date",
    max_lag: int = 20,
) -> pd.DataFrame:
    """IC 衰减分析 — 各滞后期的 IC 和 Rank IC

    Args:
        df: 含因子列和 returns_lag1~lagN 列的 DataFrame
        factor_name: 因子列名
        date_col: 日期列名
        max_lag: 最大滞后期数

    Returns:
        DataFrame with columns: [lag, ic_mean, rank_ic_mean, ic_std, rank_ic_std]
    """
    results = []
    for lag in range(1, max_lag + 1):
        lag_col = f"returns_lag{lag}"
        if lag_col not in df.columns:
            continue

        ic_list = []
        rank_ic_list = []

        for date, group in df.groupby(date_col):
            factor_vals = group[factor_name].dropna()
            return_vals = group[lag_col].dropna()
            common_idx = factor_vals.index.intersection(return_vals.index)

            if len(common_idx) < 10:
                continue

            f = factor_vals.loc[common_idx]
            r = return_vals.loc[common_idx]

            ic_list.append(f.corr(r))
            rank_ic_list.append(f.rank().corr(r.rank()))

        if ic_list:
            results.append(
                {
                    "lag": lag,
                    "ic_mean": round(np.mean(ic_list), 4),
                    "rank_ic_mean": round(np.mean(rank_ic_list), 4),
                    "ic_std": round(np.std(ic_list), 4),
                    "rank_ic_std": round(np.std(rank_ic_list), 4),
                }
            )

    return pd.DataFrame(results)
