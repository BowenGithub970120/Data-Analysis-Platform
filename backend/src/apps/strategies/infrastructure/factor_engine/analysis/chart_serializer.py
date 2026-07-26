"""
因子分析引擎 — 图表数据序列化

将分析结果转换为前端 ECharts 可直接使用的 JSON 结构。
替代 panda_factor 的 ChartData 模型，零依赖。

来源: panda_factor/analysis/factor.py return_to_chart_data / ic_sequential_to_chart_data / ...
"""

import numpy as np
import pandas as pd


def _date_to_str(idx: pd.DatetimeIndex | pd.Index) -> list[str]:
    """将日期 index 转为字符串列表"""
    if isinstance(idx, pd.DatetimeIndex):
        return idx.strftime("%Y-%m-%d").tolist()
    return [str(d) for d in idx]


# ---------- 分组收益图 ----------


def serialize_group_return(
    df_pnl: pd.DataFrame,
    group_cnt: int = 10,
    chart_type: str = "cumsum",  # 'cumsum' 累计 | 'daily' 日收益
) -> dict:
    """分组累计收益/超额收益图表数据

    Returns:
        ECharts option 格式的 dict
    """
    if df_pnl.empty:
        return {}

    # 绝对收益
    abs_series = {}
    for n in range(1, group_cnt + 1):
        col = f"group{n}_pnl"
        if col in df_pnl.columns:
            values = df_pnl[col].cumsum() if chart_type == "cumsum" else df_pnl[col]
            abs_series[f"分组{n}"] = values.values.tolist()

    if "group_ls" in df_pnl.columns:
        values = df_pnl["group_ls"].cumsum() if chart_type == "cumsum" else df_pnl["group_ls"]
        abs_series["多空组合"] = values.values.tolist()

    # 超额收益
    excess_series = {}
    for n in range(1, group_cnt + 1):
        col = f"group{n}_pro"
        if col in df_pnl.columns:
            values = df_pnl[col].cumsum() if chart_type == "cumsum" else df_pnl[col]
            excess_series[f"分组{n}"] = values.values.tolist()

    if "group_ls_pro" in df_pnl.columns:
        values = df_pnl["group_ls_pro"].cumsum() if chart_type == "cumsum" else df_pnl["group_ls_pro"]
        excess_series["多空组合"] = values.values.tolist()

    dates = _date_to_str(df_pnl.index)

    return {
        "dates": dates,
        "abs_return": abs_series,
        "excess_return": excess_series,
    }


# ---------- IC 时序图 ----------


def serialize_ic_sequential(ic_df: pd.DataFrame) -> dict:
    """IC 时序柱状图 + 累积IC折线图

    Args:
        ic_df: calc_ic_series() 的输出

    Returns:
        {dates, ic, rank_ic, cum_ic, cum_rank_ic}
    """
    if ic_df.empty:
        return {}

    dates = _date_to_str(pd.DatetimeIndex(ic_df["date"]))
    ic_values = ic_df["ic"].fillna(0).tolist()
    rank_ic_values = ic_df["rank_ic"].fillna(0).tolist()

    return {
        "dates": dates,
        "ic": ic_values,
        "rank_ic": rank_ic_values,
        "cum_ic": np.cumsum(ic_values).tolist(),
        "cum_rank_ic": np.cumsum(rank_ic_values).tolist(),
    }


# ---------- IC 密度图 ----------


def serialize_ic_density(ic_series: pd.Series, bins: int = 30) -> dict:
    """IC 密度分布直方图 + 正态拟合

    Returns:
        {bins_center, counts, normal_x, normal_y, mean, std}
    """
    ic_values = ic_series.dropna().values
    if len(ic_values) < 5:
        return {}

    counts, bin_edges = np.histogram(ic_values, bins=bins, density=True)
    bins_center = ((bin_edges[:-1] + bin_edges[1:]) / 2).tolist()

    # 正态拟合
    mean, std = np.mean(ic_values), np.std(ic_values)
    try:
        from scipy.stats import norm

        normal_x = np.linspace(ic_values.min(), ic_values.max(), 100).tolist()
        normal_y = norm.pdf(normal_x, mean, std).tolist()
    except ImportError:
        normal_x = []
        normal_y = []

    return {
        "bins_center": bins_center,
        "counts": counts.tolist(),
        "bin_edges": bin_edges.tolist(),
        "normal_x": normal_x,
        "normal_y": normal_y,
        "mean": round(mean, 4),
        "std": round(std, 4),
    }


# ---------- IC 衰减图 ----------


def serialize_ic_decay(decay_df: pd.DataFrame) -> dict:
    """IC 衰减柱状图

    Returns:
        {lags, ic_mean, rank_ic_mean, ic_std, rank_ic_std}
    """
    if decay_df.empty:
        return {}

    return {
        "lags": decay_df["lag"].tolist(),
        "ic_mean": decay_df["ic_mean"].tolist(),
        "rank_ic_mean": decay_df["rank_ic_mean"].tolist(),
        "ic_std": decay_df["ic_std"].tolist() if "ic_std" in decay_df.columns else [],
        "rank_ic_std": decay_df["rank_ic_std"].tolist() if "rank_ic_std" in decay_df.columns else [],
    }


# ---------- IC 自相关图 ----------


def serialize_ic_autocorr(acf_result: dict) -> dict:
    """IC 自相关 ACF 图

    Returns:
        {lags, acf, confint_lower, confint_upper}
    """
    acf_vals = acf_result.get("acf", [])
    confint = acf_result.get("confint", [])

    return {
        "lags": list(range(len(acf_vals))),
        "acf": acf_vals,
        "confint_lower": [ci[0] for ci in confint] if confint else [],
        "confint_upper": [ci[1] for ci in confint] if confint else [],
    }


# ---------- 统计指标表 ----------


def serialize_stats_tables(
    group_stats: pd.DataFrame,
    ic_summary: dict,
    factor_name: str,
) -> dict:
    """统计指标表 (分组 + IC)

    Returns:
        {group_stats: [...], ic_summary: {...}}
    """
    group_data = []
    if not group_stats.empty:
        group_data = group_stats.reset_index().to_dict(orient="records")

    return {
        "factor_name": factor_name,
        "group_stats": group_data,
        "ic_summary": ic_summary,
    }
