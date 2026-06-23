"""候选外生变量组合评估模块。

包含：格兰杰预筛选、互斥约束、缺失列过滤、三维排名、基准模型评估。
"""

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .config import get_base_name
from .granger import granger_filter
from .sarimax import train_single_sarimax


def evaluate_all_candidates(
    data: pd.DataFrame,
    data_raw: pd.DataFrame,
    food_weight: pd.Series,
    food_candidate: list,
    nonfood_candidate: list,
    long_params: dict,
    short_params: dict,
    train_window_months: int | None = None,
    granger_alpha: float = 0.1,
    is_long: bool = True,
    start: str = "2023-01-01",
    end: str = "2025-12-31",
) -> pd.DataFrame:
    """评估候选外生变量组合。

    长期模型：滑动窗口评估 — 以最近 N 个月作为训练集；
    短期模型：滚动 1 步前瞻。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据（含差分和滞后列）
    data_raw : pd.DataFrame
        原始数据（用于格兰杰检验）
    food_weight : pd.Series
        食品权重序列
    food_candidate : list[list[str]]
        食品候选外生变量组合
    nonfood_candidate : list[list[str]]
        非食品候选外生变量组合
    long_params : dict
        长期 SARIMAX 参数
    short_params : dict
        短期 SARIMAX 参数
    train_window_months : int or None
        训练窗口月数，None 表示用 132 个月
    granger_alpha : float
        格兰杰检验显著性阈值，默认 0.1
    is_long : bool
        True=长期评估，False=短期评估
    start : str
        评估起始日期
    end : str
        评估结束日期

    Returns
    -------
    pd.DataFrame
        包含综合排名、食品变量、非食品变量、RMSE均值、RMSE标准差、方向胜率的 DataFrame
    """
    test_idx = data.loc[start:end].index
    model_params = long_params if is_long else short_params
    total_res = []

    # ---- 格兰杰因果预筛选 ----
    food_passed, nonfood_passed = granger_filter(data_raw, food_candidate, nonfood_candidate, alpha=granger_alpha)

    # ---- 过滤食品候选组合：猪肉/母猪互斥 + 缺列容错 + 格兰杰筛选 ----
    food_filtered = []
    for combo in food_candidate:
        # 猪肉/能繁母猪互斥约束：不同时包含 pork_l* 和 sow_l*
        has_pork = any("pork_l" in v for v in combo)
        has_sow = any("sow_l" in v for v in combo)
        if has_pork and has_sow:
            continue
        # 缺列容错：所需列必须全部存在于 data.columns
        if not all(c in data.columns for c in combo):
            continue
        # 格兰杰预筛选：所有非春节外生变量必须通过检验
        non_spring_bases = [
            get_base_name(v) for v in combo if get_base_name(v) not in ("spring_pre", "spring_dur", "spring_post")
        ]
        if non_spring_bases and not all(v in food_passed for v in non_spring_bases):
            continue
        food_filtered.append(combo)

    # ---- 过滤非食品候选组合：缺列容错 + 格兰杰筛选 ----
    nonfood_filtered = []
    for combo in nonfood_candidate:
        if not all(c in data.columns for c in combo):
            continue
        non_spring_bases = [
            get_base_name(v) for v in combo if get_base_name(v) not in ("spring_pre", "spring_dur", "spring_post")
        ]
        if non_spring_bases and not all(v in nonfood_passed for v in non_spring_bases):
            continue
        nonfood_filtered.append(combo)

    if not food_filtered or not nonfood_filtered:
        print("   警告：所有候选组合均被过滤，无法评估")
        return pd.DataFrame(columns=["综合排名", "食品变量", "非食品变量", "RMSE均值", "RMSE标准差", "方向胜率"])

    for food_ex in food_filtered:
        for nf_ex in nonfood_filtered:
            rmse_list, dir_list = [], []
            if is_long:
                for k in range(0, len(test_idx), 6):
                    test_period = test_idx[k : k + 12]
                    if len(test_period) < 12:
                        break

                    window_end = test_period[-1]
                    n_months = train_window_months or 132
                    window_start = window_end - pd.DateOffset(months=n_months)
                    window_data = data.loc[window_start:window_end]

                    if len(window_data) < 12:
                        continue
                    train_dt = window_data.iloc[:-12]
                    test_dt = window_data.iloc[-12:]

                    m1 = train_single_sarimax(train_dt, food_ex, model_params["food"], True)
                    m2 = train_single_sarimax(train_dt, nf_ex, model_params["nonfood"], False)
                    if not m1 or not m2:
                        continue

                    f_pred = m1.get_forecast(12, exog=test_dt[food_ex]).predicted_mean
                    nf_pred = m2.get_forecast(12, exog=test_dt[nf_ex]).predicted_mean

                    w = food_weight.loc[: train_dt.index[-1]].iloc[-12:].mean() / 100
                    cpi_pred = f_pred * w + nf_pred * (1 - w)
                    actual = test_dt["cpi_ring"]

                    rmse = np.sqrt(np.mean((cpi_pred - actual) ** 2))
                    dir_acc = np.mean((cpi_pred > 0) == (actual > 0))
                    rmse_list.append(rmse)
                    dir_list.append(dir_acc)
                if not rmse_list:
                    continue
                mean_rmse = np.mean(rmse_list)
                std_rmse = np.std(rmse_list)
                mean_dir = np.mean(dir_list)
            else:
                pred_list, act_list = [], []
                for dt in test_idx:
                    train_end = dt - pd.DateOffset(months=1)
                    n_months = train_window_months or 132
                    train_dt = data.loc[:train_end].iloc[-n_months:]
                    if len(train_dt) < 24:
                        continue

                    m1 = train_single_sarimax(train_dt, food_ex, model_params["food"], True)
                    m2 = train_single_sarimax(train_dt, nf_ex, model_params["nonfood"], False)
                    if not m1 or not m2:
                        continue

                    ex1 = data.loc[[dt], food_ex]
                    ex2 = data.loc[[dt], nf_ex]

                    f_p = m1.get_forecast(1, exog=ex1).predicted_mean.iloc[0]
                    nf_p = m2.get_forecast(1, exog=ex2).predicted_mean.iloc[0]

                    w = food_weight.loc[:train_end].iloc[-12:].mean() / 100
                    pred_list.append(f_p * w + nf_p * (1 - w))
                    act_list.append(data.loc[dt, "cpi_ring"])
                if not pred_list:
                    continue
                mean_rmse = np.sqrt(np.mean((np.array(pred_list) - np.array(act_list)) ** 2))
                std_rmse = np.std(np.array(pred_list) - np.array(act_list))
                mean_dir = np.mean((np.array(pred_list) > 0) == (np.array(act_list) > 0))

            total_res.append(
                {
                    "食品变量": str(food_ex),
                    "非食品变量": str(nf_ex),
                    "RMSE均值": mean_rmse,
                    "RMSE标准差": std_rmse,
                    "方向胜率": mean_dir,
                }
            )

    # ---- 基准模型（无外生变量） ----
    rmse_list, dir_list = [], []
    pred_list, act_list = [], []
    if is_long:
        for k in range(0, len(test_idx), 6):
            test_period = test_idx[k : k + 12]
            if len(test_period) < 12:
                break

            window_end = test_period[-1]
            n_months = train_window_months or 132
            window_start = window_end - pd.DateOffset(months=n_months)
            window_data = data.loc[window_start:window_end]

            if len(window_data) < 12:
                continue

            train_dt = window_data.iloc[:-12]
            test_dt = window_data.iloc[-12:]

            food_train = train_dt["food_ring"].dropna()
            nf_train = train_dt["non_food_ring"].dropna()
            if len(food_train) < 24 or len(nf_train) < 24 or test_dt["cpi_ring"].isna().any():
                continue

            m1 = SARIMAX(
                food_train,
                order=model_params["food"]["order"],
                seasonal_order=model_params["food"]["seasonal_order"],
                enforce_stationarity=True,
                enforce_invertibility=True,
            ).fit(disp=False)
            m2 = SARIMAX(
                nf_train,
                order=model_params["nonfood"]["order"],
                seasonal_order=model_params["nonfood"]["seasonal_order"],
                enforce_stationarity=True,
                enforce_invertibility=True,
            ).fit(disp=False)

            f_pred = m1.get_forecast(12).predicted_mean
            nf_pred = m2.get_forecast(12).predicted_mean

            w = food_weight.loc[: train_dt.index[-1]].iloc[-12:].mean() / 100
            cpi_pred = f_pred * w + nf_pred * (1 - w)
            actual = test_dt["cpi_ring"]

            rmse_list.append(np.sqrt(np.mean((cpi_pred - actual) ** 2)))
            dir_list.append(np.mean((cpi_pred > 0) == (actual > 0)))
    else:
        for dt in test_idx:
            train_end = dt - pd.DateOffset(months=1)
            n_months = train_window_months or 132
            train_dt = data.loc[:train_end].iloc[-n_months:]
            if len(train_dt) < 24:
                continue

            food_train = train_dt["food_ring"].dropna()
            nf_train = train_dt["non_food_ring"].dropna()
            if len(food_train) < 24 or len(nf_train) < 24:
                continue

            m1 = SARIMAX(
                food_train,
                order=model_params["food"]["order"],
                seasonal_order=model_params["food"]["seasonal_order"],
                enforce_stationarity=True,
                enforce_invertibility=True,
            ).fit(disp=False)
            m2 = SARIMAX(
                nf_train,
                order=model_params["nonfood"]["order"],
                seasonal_order=model_params["nonfood"]["seasonal_order"],
                enforce_stationarity=True,
                enforce_invertibility=True,
            ).fit(disp=False)

            f_p = m1.get_forecast(1).predicted_mean.iloc[0]
            nf_p = m2.get_forecast(1).predicted_mean.iloc[0]

            w = food_weight.loc[:train_end].iloc[-12:].mean() / 100
            pred_list.append(f_p * w + nf_p * (1 - w))
            act_list.append(data.loc[dt, "cpi_ring"])
        if pred_list:
            mean_rmse = np.sqrt(np.mean((np.array(pred_list) - np.array(act_list)) ** 2))
            std_rmse = np.std(np.array(pred_list) - np.array(act_list))
            mean_dir = np.mean((np.array(pred_list) > 0) == (np.array(act_list) > 0))
            total_res.append(
                {
                    "食品变量": "no_exog",
                    "非食品变量": "no_exog",
                    "RMSE均值": mean_rmse,
                    "RMSE标准差": std_rmse,
                    "方向胜率": mean_dir,
                }
            )

    if rmse_list and is_long:
        total_res.append(
            {
                "食品变量": "no_exog",
                "非食品变量": "no_exog",
                "RMSE均值": np.mean(rmse_list),
                "RMSE标准差": np.std(rmse_list),
                "方向胜率": np.mean(dir_list),
            }
        )

    if len(total_res) == 0:
        print("   警告：无有效候选模型（可能因差分/滞后导致有效样本不足）")
        return pd.DataFrame(columns=["综合排名", "食品变量", "非食品变量", "RMSE均值", "RMSE标准差", "方向胜率"])

    df = pd.DataFrame(total_res)
    df["rank_rmse"] = df["RMSE均值"].rank(ascending=True)
    df["rank_std"] = df["RMSE标准差"].rank(ascending=True)
    df["rank_dir"] = df["方向胜率"].rank(ascending=False)
    df["综合排名"] = (df["rank_rmse"] + df["rank_std"] + df["rank_dir"]).rank(ascending=True)
    df = df.sort_values("综合排名").reset_index(drop=True)

    print("\n候选模型综合排名结果：")
    print(
        df[["综合排名", "食品变量", "非食品变量", "RMSE均值", "RMSE标准差", "方向胜率"]].round(4).to_string(index=False)
    )
    return df
