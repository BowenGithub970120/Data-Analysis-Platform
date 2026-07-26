"""
因子分析引擎 — 分组回测

2-20 组的年化收益/超额/回撤/波动/换手率/月胜率/夏普/信息比率

来源: panda_factor/analysis/factor.py start_backtest() + cal_df_info1()
"""

import logging
import math

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def grouping_factor(
    df: pd.DataFrame,
    factor_name: str,
    group_cnt: int = 10,
    date_col: str = "date",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """截面分组 (qcut) + 基准收益

    Args:
        df: 含因子列和未来收益列的 DataFrame
        factor_name: 因子列名
        group_cnt: 分组数 2-20
        date_col: 日期列名

    Returns:
        (df_grouped, df_benchmark)
        df_grouped: 原始 df 增加 '{factor_name}_group' 列
        df_benchmark: 每日基准收益率
    """
    if group_cnt < 2 or group_cnt > 20:
        logger.warning(f"分组数 {group_cnt} 超出范围 (2-20), 使用默认值 10")
        group_cnt = 10

    benchmark_pct = {}
    grouped_dfs = []

    for date, group in df.groupby(date_col):
        # 计算基准收益率 (全市场均值)
        bm = {}
        for period in [1, 3, 5, 10, 20, 30]:
            col = f"{period}day_return"
            if col in group.columns:
                bm[f"{period}D_m"] = group[col].mean()
        benchmark_pct[date] = bm

        # 去掉不可交易股票
        if "unable_trade" in group.columns:
            group = group[group["unable_trade"] == 0]
        if group.empty:
            continue

        new_group = group.copy()

        # 检查唯一值数
        if group[factor_name].dropna().nunique() < group_cnt:
            logger.debug(f"因子 {factor_name}, {date}, 唯一值 < {group_cnt}, 跳过")
            continue

        try:
            # 噪声确保唯一分箱边界
            noise = np.random.normal(0, 1e-10, size=group[factor_name].dropna().shape)
            noisy_values = group[factor_name].dropna().values + noise
            # labels=False 返回 0-based int, +1 转为 1-based
            bins = pd.qcut(noisy_values, q=group_cnt, labels=False) + 1
            new_group.loc[group[factor_name].dropna().index, f"{factor_name}_group"] = bins
        except ValueError as e:
            logger.debug(f"分组失败: {factor_name}, {date}: {e}")
            continue

        grouped_dfs.append(new_group)

    df_grouped = pd.concat(grouped_dfs) if grouped_dfs else pd.DataFrame()
    df_benchmark = pd.DataFrame(benchmark_pct).T

    return df_grouped, df_benchmark


def calc_group_pnl(
    df_grouped: pd.DataFrame,
    factor_name: str,
    period: int = 1,
    predict_direction: int = 0,
    group_cnt: int = 10,
    date_col: str = "date",
) -> pd.DataFrame:
    """计算分组收益和多空组合收益

    Args:
        df_grouped: grouping_factor() 输出的带分组列的 DataFrame
        factor_name: 因子名
        period: 调仓周期
        predict_direction: 0=因子值越小越好, 1=因子值越大越好
        group_cnt: 分组数
        date_col: 日期列名

    Returns:
        DataFrame with columns: group1_pnl, group1_pro, ..., group_ls, group_ls_pro, ...
    """
    if df_grouped.empty:
        return pd.DataFrame()

    return_col = f"{period}day_return"
    if return_col not in df_grouped.columns:
        logger.error(f"缺少 {return_col} 列")
        return pd.DataFrame()

    pnl_dict = {}
    group_col = f"{factor_name}_group"
    day_count = 0

    for date, group in df_grouped.groupby(date_col):
        if group.empty or group_col not in group.columns:
            continue

        if day_count % period != 0:
            day_count += 1
            continue
        day_count += 1

        pnl_child = {}
        for n in range(1, group_cnt + 1):
            mask = group[group_col] == n
            if mask.any():
                pnl_child[f"group{n}_pnl"] = group.loc[mask, return_col].mean()

        if pnl_child:
            pnl_dict[date] = pnl_child

    df_pnl = pd.DataFrame(pnl_dict).T
    if df_pnl.empty:
        return df_pnl

    # 基准超额 (用全市场均值)
    for n in range(1, group_cnt + 1):
        if f"group{n}_pnl" in df_pnl.columns:
            benchmark = df_pnl[[f"group{n}_pnl" for n in range(1, group_cnt + 1)]].mean(axis=1)
            df_pnl[f"group{n}_pro"] = df_pnl[f"group{n}_pnl"] - benchmark

    # 多空组合
    if "group1_pnl" in df_pnl.columns and f"group{group_cnt}_pnl" in df_pnl.columns:
        if predict_direction == 0:
            df_pnl["group_ls"] = df_pnl["group1_pnl"] - df_pnl[f"group{group_cnt}_pnl"]
            df_pnl["group_ls_pro"] = df_pnl["group1_pro"] - df_pnl[f"group{group_cnt}_pro"]
        else:
            df_pnl["group_ls"] = df_pnl[f"group{group_cnt}_pnl"] - df_pnl["group1_pnl"]
            df_pnl["group_ls_pro"] = df_pnl[f"group{group_cnt}_pro"] - df_pnl["group1_pro"]

    # 多空组合2 (group_cnt >= 4)
    if group_cnt >= 4 and "group2_pnl" in df_pnl.columns:
        if predict_direction == 0:
            df_pnl["group_ls_2"] = df_pnl["group2_pnl"] - df_pnl[f"group{group_cnt - 1}_pnl"]
            df_pnl["group_ls_2_pro"] = df_pnl["group2_pro"] - df_pnl[f"group{group_cnt - 1}_pro"]
        else:
            df_pnl["group_ls_2"] = df_pnl[f"group{group_cnt - 1}_pnl"] - df_pnl["group2_pnl"]
            df_pnl["group_ls_2_pro"] = df_pnl[f"group{group_cnt - 1}_pro"] - df_pnl["group2_pro"]

    return df_pnl


def calc_group_stats(
    df_pnl: pd.DataFrame,
    period: int = 1,
    group_cnt: int = 10,
    commission: float = 0.002,
) -> pd.DataFrame:
    """计算分组统计指标

    Returns:
        DataFrame: 行=各组+多空, 列=年化收益/超额/回撤/波动/夏普/信息比率/换手率/月胜率
    """
    if df_pnl.empty:
        return pd.DataFrame()

    rows = []
    for n in range(1, group_cnt + 1):
        pnl_col = f"group{n}_pnl"
        pro_col = f"group{n}_pro"
        if pnl_col not in df_pnl.columns:
            continue
        rows.append(_calc_single_stats(df_pnl[pnl_col], df_pnl.get(pro_col), period, f"分组{n}"))

    # 多空组合
    for ls_col, ls_pro_col, label in [
        ("group_ls", "group_ls_pro", "多空组合"),
        ("group_ls_2", "group_ls_2_pro", "多空组合2"),
    ]:
        if ls_col in df_pnl.columns:
            rows.append(_calc_single_stats(df_pnl[ls_col], df_pnl.get(ls_pro_col), period, label))

    return pd.DataFrame(rows).set_index("name")


def _calc_single_stats(
    group_return: pd.Series,
    group_pro: "pd.Series | None",
    period: int,
    name: str,
) -> dict:
    """计算单组统计指标"""
    r = group_return.dropna()
    if r.empty:
        return {"name": name}

    annualized_return = r.mean() * (252 / period)
    annualized_volatility = r.std() * np.sqrt(252 / period)

    # 最大回撤
    cumulative = np.cumsum(r.values)
    running_max = np.maximum.accumulate(cumulative)
    drawdowns = running_max - cumulative
    max_drawdown = np.max(drawdowns) if len(drawdowns) > 0 else 0

    # 夏普
    sharpe = (annualized_return - 0.025) / annualized_volatility if annualized_volatility != 0 else 0
    if not math.isfinite(sharpe):
        sharpe = 0

    # 月度胜率
    try:
        monthly = group_return.groupby(pd.Grouper(freq="M")).sum()
        win_rate = (monthly > 0).sum() / len(monthly) if len(monthly) > 0 else 0
    except Exception as _exc:
        logger.exception("Suppressed error in group_backtest")
        win_rate = 0

    result = {
        "name": name,
        "年化收益率": round(annualized_return, 4),
        "年化波动": round(annualized_volatility, 4),
        "最大回撤": round(max_drawdown, 4),
        "夏普比率": round(sharpe, 4),
        "月度胜率": round(win_rate, 4),
    }

    # 超额指标
    if group_pro is not None and not group_pro.dropna().empty:
        pro = group_pro.dropna()
        excess_annualized = pro.mean() * (252 / period)
        excess_volatility = pro.std() * np.sqrt(252 / period)

        cum_pro = np.cumsum(pro.values)
        running_max_pro = np.maximum.accumulate(cum_pro)
        max_dd_pro = np.max(running_max_pro - cum_pro) if len(cum_pro) > 0 else 0

        tracking_error = np.sqrt(np.sum(pro**2) / (len(pro) - 1)) if len(pro) > 1 else 0
        if not math.isfinite(tracking_error):
            tracking_error = 0

        ir = excess_annualized / excess_volatility if excess_volatility != 0 else 0
        if not math.isfinite(ir):
            ir = 0

        try:
            monthly_pro = group_pro.groupby(pd.Grouper(freq="M")).sum()
            pro_win_rate = (monthly_pro > 0).sum() / len(monthly_pro) if len(monthly_pro) > 0 else 0
        except Exception as _exc:
            logger.exception("Suppressed error in group_backtest")
            pro_win_rate = 0

        result.update(
            {
                "超额年化": round(excess_annualized, 4),
                "超额年化波动": round(excess_volatility, 4),
                "超额最大回撤": round(max_dd_pro, 4),
                "跟踪误差": round(tracking_error, 4),
                "信息比率": round(ir, 4),
                "超额月度胜率": round(pro_win_rate, 4),
            }
        )

    return result
