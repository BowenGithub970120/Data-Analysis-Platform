"""CPI预测模块。

包含长期预测、拟合值获取、短期单点预测。
"""

import logging

logger = logging.getLogger(__name__)


import numpy as np
import pandas as pd

from .sarimax import train_single_sarimax


def forecast_long_cpi(
    model_food,
    model_nonfood,
    food_weight: pd.Series,
    steps: int,
    exog_fut: pd.DataFrame,
    best_long_exog: dict,
    data: pd.DataFrame,
) -> pd.DataFrame:
    """长期CPI预测：基于已训练的食品/非食品模型进行多步前瞻。

    返回包含环比预测、同比预测和置信区间的 DataFrame。

    Parameters
    ----------
    model_food : SARIMAXResultsWrapper
        已训练的食品CPI模型
    model_nonfood : SARIMAXResultsWrapper
        已训练的非食品CPI模型
    food_weight : pd.Series
        食品权重序列
    steps : int
        预测步数（月数）
    exog_fut : pd.DataFrame
        未来外生变量 DataFrame（index 为预测日期）
    best_long_exog : dict
        最优长期外生变量组合，含 food 和 nonfood 键
    data : pd.DataFrame
        历史数据（用于计算同比的历史环比值）

    Returns
    -------
    pd.DataFrame
        包含列：food_ring, nonfood_ring, cpi_ring, lower, upper, cpi_yoy

    Raises
    ------
    ValueError
        模型未训练或外生变量含 NaN/Inf 时抛出
    """
    if model_food is None or model_nonfood is None:
        raise ValueError("请先训练长期模型")

    # ── 防御性检查：确保 exog_fut 子集无 NaN/Inf ──
    food_exog = exog_fut[best_long_exog["food"]]
    nonfood_exog = exog_fut[best_long_exog["nonfood"]]
    for label, exog_sub in [("food", food_exog), ("nonfood", nonfood_exog)]:
        if exog_sub.isna().any().any() or np.isinf(exog_sub.values).any():
            raise ValueError(
                f"外生变量({label})仍含 NaN/Inf，预测无法继续。缺失列: {list(exog_sub.columns[exog_sub.isna().any()])}"
            )

    f_pred_obj = model_food.get_forecast(steps, exog=exog_fut[best_long_exog["food"]])
    nf_pred_obj = model_nonfood.get_forecast(steps, exog=exog_fut[best_long_exog["nonfood"]])
    f_pred = f_pred_obj.predicted_mean
    nf_pred = nf_pred_obj.predicted_mean

    # 标准误差：通过 summary_frame() 获取
    try:
        f_se = f_pred_obj.summary_frame().iloc[:, 1]
    except Exception as _exc:
        logger.exception("Suppressed error in forecaster")
        f_se = pd.Series(0.0, index=f_pred.index)
    try:
        nf_se = nf_pred_obj.summary_frame().iloc[:, 1]
    except Exception as _exc:
        logger.exception("Suppressed error in forecaster")
        nf_se = pd.Series(0.0, index=nf_pred.index)

    w = food_weight.iloc[-12:].mean() / 100
    res = pd.DataFrame(index=exog_fut.index)
    res["food_ring"] = f_pred.values
    res["nonfood_ring"] = nf_pred.values
    cpi_pred = res["food_ring"] * w + res["nonfood_ring"] * (1 - w)
    res["cpi_ring"] = cpi_pred

    # 置信区间：delta 法计算加权组合的不确定性，95% 置信水平
    z = 1.96
    combined_se = np.sqrt((w * f_se.values) ** 2 + ((1 - w) * nf_se.values) ** 2)
    res["lower"] = cpi_pred - z * combined_se
    res["upper"] = cpi_pred + z * combined_se

    hist_ring = data["cpi_ring"].dropna().iloc[-11:].values
    if len(hist_ring) < 11:
        raise ValueError("CPI 同比计算需要至少 11 个历史值")
    yoy_list = []
    ring_arr = res["cpi_ring"].values
    for i in range(steps):
        if i < 12:
            seq = np.concatenate([hist_ring[i:], ring_arr[: i + 1]])
        else:
            seq = ring_arr[i - 11 : i + 1]
        yoy = (np.prod(1 + seq / 100) - 1) * 100
        yoy_list.append(yoy)
    res["cpi_yoy"] = yoy_list

    total_growth = (np.prod(1 + res["cpi_ring"] / 100) - 1) * 100

    print("\n长期预测完成")
    print(f"   预测期：{res.index.min().date()} 至 {res.index.max().date()}")
    print(f"   全年CPI环比连乘累计涨幅：{total_growth:.2f}%")
    print(f"   年末CPI同比预测：{res['cpi_yoy'].iloc[-1]:.2f}%")

    return res


def get_predictions(model_food, model_nonfood, food_weight: pd.Series) -> pd.DataFrame:
    """返回训练期拟合值（模型对历史数据的拟合），用于图表绿线。

    Parameters
    ----------
    model_food : SARIMAXResultsWrapper
        已训练的食品CPI模型
    model_nonfood : SARIMAXResultsWrapper
        已训练的非食品CPI模型
    food_weight : pd.Series
        食品权重序列

    Returns
    -------
    pd.DataFrame
        index 为日期，包含 cpi_ring 列
    """
    if model_food is None or model_nonfood is None:
        return pd.DataFrame()
    food_fv = model_food.fittedvalues
    nf_fv = model_nonfood.fittedvalues
    common_idx = food_fv.index.intersection(nf_fv.index)
    fw = food_weight.reindex(common_idx) / 100
    cpi_fv = food_fv[common_idx] * fw + nf_fv[common_idx] * (1 - fw)
    cpi_fv.name = "cpi_ring"
    result = pd.DataFrame(cpi_fv)
    result.index.name = "date"
    return result


def forecast_short_single(
    data: pd.DataFrame,
    food_weight: pd.Series,
    best_short_exog: dict,
    short_params: dict,
    pred_date,
) -> float:
    """短期单点预测：基于预测日期前132个月数据训练模型并预测单个月份。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    food_weight : pd.Series
        食品权重序列
    best_short_exog : dict
        最优短期外生变量组合，含 food 和 nonfood 键
    short_params : dict
        短期 SARIMAX 参数
    pred_date : pd.Timestamp or str
        预测目标月份

    Returns
    -------
    float
        预测的 CPI 环比值

    Raises
    ------
    ValueError
        模型训练失败时抛出
    """
    train_end = pred_date - pd.DateOffset(months=1)
    train_dt = data.loc[:train_end].iloc[-132:]

    m1 = train_single_sarimax(train_dt, best_short_exog["food"], short_params["food"], True)
    m2 = train_single_sarimax(train_dt, best_short_exog["nonfood"], short_params["nonfood"], False)
    if not m1 or not m2:
        raise ValueError("模型训练失败")

    ex1 = data.loc[[pred_date], best_short_exog["food"]]
    ex2 = data.loc[[pred_date], best_short_exog["nonfood"]]

    f_p = m1.get_forecast(1, exog=ex1).predicted_mean.iloc[0]
    nf_p = m2.get_forecast(1, exog=ex2).predicted_mean.iloc[0]

    w = food_weight.loc[:train_end].iloc[-12:].mean() / 100
    return f_p * w + nf_p * (1 - w)


def forecast_sub_items(
    sub_models: dict,
    sub_orders: dict,
    steps: int,
    exog_fut: pd.DataFrame,
    sub_endog_map: dict = None,
) -> pd.DataFrame:
    """对 6 个食品子项进行未来多步预测。

    Parameters
    ----------
    sub_models : dict
        {endog_col: SARIMAXResultsWrapper}
    sub_orders : dict
        {endog_col: {order, seasonal_order, ...}}
    steps : int
        预测步数
    exog_fut : pd.DataFrame
        未来外生变量（index 为预测日期）
    sub_endog_map : dict, optional
        {endog_col: exog_col}，默认使用 config.SUB_ENDOG_MAP

    Returns
    -------
    pd.DataFrame
        index 为预测日期，列为各子项环比列名
    """
    from .config import SUB_ENDOG_MAP as _MAP

    if sub_endog_map is None:
        sub_endog_map = _MAP

    spring_cols = ["spring_pre", "spring_dur", "spring_post"]
    fut_idx = exog_fut.index[:steps]
    result = pd.DataFrame(index=fut_idx)

    for endog_col, exog_col in sub_endog_map.items():
        model = sub_models.get(endog_col)
        if model is None:
            result[endog_col] = np.nan
            continue

        # 构建外生变量子集
        exog_cols = [c for c in spring_cols + [exog_col] if c in exog_fut.columns]
        if not exog_cols:
            result[endog_col] = np.nan
            continue

        try:
            pred = model.get_forecast(steps, exog=exog_fut[exog_cols]).predicted_mean
            result[endog_col] = pred.values
        except Exception:
            result[endog_col] = np.nan

    return result


def sub_synthesis_forecast(
    sub_pred: pd.DataFrame,
    sub_weights: dict,
    food_weight_total: float = 17.65,
    nonfood_pred: pd.Series = None,
) -> pd.DataFrame:
    """方案A：子项预测值加权合成 food_ring，再与 nonfood_ring 合成 cpi_ring。

    合成公式：
        food_ring   = Σ (sub_pred_i × w_i / W_food)
        cpi_ring    = food_ring × food_weight_total/100 + nonfood_ring × (1 - food_weight_total/100)

    注意：当部分子项缺失预测值或权重时，归一化仅基于既有预测值又有权重的子项，
    合成结果反映的是有效子项之间的相对权重，不代表食品整体的准确估计。

    Parameters
    ----------
    sub_pred : pd.DataFrame
        子项预测值，index 为预测日期，列为 endog_col
    sub_weights : dict
        {endog_col: 权重值（float）}
    food_weight_total : float
        食品在 CPI 中的总权重（%），默认 17.65
    nonfood_pred : pd.Series, optional
        非食品环比预测值，不传时使用 0

    Returns
    -------
    pd.DataFrame
        含 food_ring, cpi_ring 列，index 与 sub_pred 一致
    """
    result = pd.DataFrame(index=sub_pred.index)
    result["food_ring"] = 0.0

    # 仅保留有预测值的子项权重，避免有权重但无预测值时稀释归一化
    effective_weights = {col: w for col, w in sub_weights.items() if col in sub_pred.columns}
    skipped = {col: w for col, w in sub_weights.items() if col not in sub_pred.columns}
    if skipped:
        logger.warning(
            "以下子项有权重但无预测值，已从合成中排除: %s",
            {k: f"{v:.4f}" for k, v in skipped.items()},
        )

    weight_sum = sum(effective_weights.values())

    if weight_sum == 0:
        logger.warning(
            "子项权重之和为 0（有效子项数: %d），food_ring 将保持为 0，"
            "CPI 环比仅由 nonfood_ring 驱动。请检查子项权重数据是否完整。",
            len(effective_weights),
        )
        for col, w in effective_weights.items():
            logger.info("  子项 %s 权重: %s", col, w)

    for col, w in effective_weights.items():
        if weight_sum > 0:
            result["food_ring"] += sub_pred[col] * (w / weight_sum)

    # 合成 CPI 环比
    fw = food_weight_total / 100.0
    if nonfood_pred is not None:
        result["cpi_ring"] = result["food_ring"] * fw + nonfood_pred * (1 - fw)
    else:
        result["cpi_ring"] = result["food_ring"] * fw

    return result
