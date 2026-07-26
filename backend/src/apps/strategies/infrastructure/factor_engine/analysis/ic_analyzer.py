"""
因子分析引擎 — IC 分析器

计算截面 IC / Rank_IC / ICIR / t-stat / p-value / 单调性 / P(IC>0.02) / P(IC<-0.02)

来源: panda_factor/analysis/factor.py cal_df_info2() + start_backtest() 中的 IC 部分
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def calc_ic_series(
    df: pd.DataFrame,
    factor_name: str,
    return_col: str = "1day_return",
    date_col: str = "date",
) -> pd.DataFrame:
    """计算每日截面 IC 和 Rank IC 序列

    Args:
        df: 含因子列和收益率列的 DataFrame, 需有日期列
        factor_name: 因子列名
        return_col: 收益率列名
        date_col: 日期列名

    Returns:
        DataFrame with columns: [date, ic, rank_ic, ir, n_stocks]
    """
    results = []
    group_key = date_col if date_col in df.columns else None
    if not group_key:
        logger.warning("缺少日期列, 无法计算截面 IC")
        return pd.DataFrame()

    for date, group in df.groupby(group_key):
        factor_vals = group[factor_name].dropna()
        return_vals = group[return_col].dropna()

        # 取交集
        common_idx = factor_vals.index.intersection(return_vals.index)
        if len(common_idx) < 10:
            continue

        f = factor_vals.loc[common_idx]
        r = return_vals.loc[common_idx]

        ic = f.corr(r)
        rank_ic = f.rank().corr(r.rank())
        ir = ic * np.sqrt(len(common_idx))  # 信息比率 = IC * sqrt(N)

        results.append(
            {
                "date": date,
                "ic": ic,
                "rank_ic": rank_ic,
                "ir": ir,
                "n_stocks": len(common_idx),
            }
        )

    return pd.DataFrame(results)


def calc_ic_summary(
    ic_df: pd.DataFrame,
    factor_name: str,
) -> dict:
    """汇总 IC 统计指标

    Args:
        ic_df: calc_ic_series() 的输出
        factor_name: 因子名

    Returns:
        dict: {IC_mean, Rank_IC, IC_std, IC_IR, IR, P(IC>0.02), P(IC<-0.02), t_stat, p_value, monotonicity}
    """
    if ic_df.empty:
        return {}

    ic_value = ic_df["ic"].fillna(0)
    rank_ic_value = ic_df["rank_ic"].fillna(0)
    ir_value = ic_df["ir"].fillna(0)

    result = {
        "IC_mean": round(ic_value.mean(), 4),
        "Rank_IC": round(rank_ic_value.mean(), 4),
        "IC_std": round(ic_value.std(), 4),
        "IC_IR": round(ic_value.mean() / ic_value.std(), 4) if ic_value.std() != 0 else 0,
        "IR": round(ir_value.mean(), 4),
        "P(IC>0.02)": round((ic_value > 0.02).sum() / len(ic_value), 4),
        "P(IC<-0.02)": round((ic_value < -0.02).sum() / len(ic_value), 4),
    }

    # t-test (scipy 可选)
    try:
        from scipy.stats import ttest_1samp

        t_stat, p_value = ttest_1samp(ic_value, popmean=0)
        result["t_stat"] = round(t_stat, 4)
        result["p_value"] = round(p_value, 4)
    except ImportError:
        # 手动计算简化版 t-test
        n = len(ic_value)
        if ic_value.std() != 0:
            t_stat = ic_value.mean() / (ic_value.std() / np.sqrt(n))
            result["t_stat"] = round(t_stat, 4)
            result["p_value"] = None  # 需要 scipy
        else:
            result["t_stat"] = 0
            result["p_value"] = None

    result["monotonicity"] = None  # 需要分组回测结果, 由 factor_analyzer 填充

    return result
