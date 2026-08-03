"""CPI预测模块。

包含长期预测、拟合值获取、短期单点预测。
"""

import logging

logger = logging.getLogger(__name__)


import numpy as np
import pandas as pd

from .sarimax import train_single_sarimax


def _compute_cpi_yoy(ring_series: pd.Series, hist_ring: np.ndarray, steps: int) -> list:
    """从环比预测值计算同比（环比连乘）。

    Parameters
    ----------
    ring_series : pd.Series
        预测的 cpi_ring 环比序列
    hist_ring : np.ndarray
        历史最近 11 个 cpi_ring 值（用于计算前 12 个月的同比）
    steps : int
        预测步数

    Returns
    -------
    list[float]
        同比序列，长度 = steps
    """
    if len(hist_ring) < 11:
        raise ValueError("CPI 同比计算需要至少 11 个历史值")
    # 防御性 NaN 处理：剔除 hist_ring 中的 NaN，用最近有效值填充
    hist_ring_clean = np.array(hist_ring, dtype=float)
    if np.isnan(hist_ring_clean).any():
        logger.warning("hist_ring 含 %d 个 NaN，将用 ffill+bfill 填充", np.isnan(hist_ring_clean).sum())
        # 使用 pd.Series.ffill().bfill() 替代 np.interp，避免边界 NaN 外推偏差
        hist_ring_clean = pd.Series(hist_ring_clean, dtype=float).ffill().bfill().values
    yoy_list = []
    ring_arr = ring_series.values
    for i in range(steps):
        # 检查当前预测值是否为 NaN
        if np.isnan(ring_arr[: i + 1]).any():
            yoy_list.append(np.nan)
            continue
        if i < 12:
            seq = np.concatenate([hist_ring_clean[i:], ring_arr[: i + 1]])
        else:
            seq = ring_arr[i - 11 : i + 1]
        yoy = (np.prod(1 + seq / 100) - 1) * 100
        yoy_list.append(yoy)
    return yoy_list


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

    # 防御性 NaN 检查：个别预测值为 NaN 时用 0 替代，防止 NaN 传播到 cpi_ring
    if f_pred.isna().any():
        logger.warning("食品模型预测含 %d 个 NaN，已替换为 0", f_pred.isna().sum())
        f_pred = f_pred.fillna(0.0)
    if nf_pred.isna().any():
        logger.warning("非食品模型预测含 %d 个 NaN，已替换为 0", nf_pred.isna().sum())
        nf_pred = nf_pred.fillna(0.0)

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

    w_raw = food_weight.iloc[-12:].dropna()
    w = w_raw.mean() / 100 if len(w_raw) > 0 else 0.30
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
    res["cpi_yoy"] = _compute_cpi_yoy(res["cpi_ring"], hist_ring, steps)

    # 全年累计涨幅：NaN-safe
    ring_vals = res["cpi_ring"].values
    ring_vals_clean = np.where(np.isnan(ring_vals), 0.0, ring_vals)
    total_growth = (np.prod(1 + ring_vals_clean / 100) - 1) * 100

    logger.info("长期预测完成")
    logger.info("   预测期：%s 至 %s", res.index.min().date(), res.index.max().date())
    logger.info("   全年CPI环比连乘累计涨幅：%.2f%%", total_growth)
    logger.info("   年末CPI同比预测：%.2f%%", res["cpi_yoy"].iloc[-1])

    # 将 total_growth 存入 DataFrame.attrs 供调用方提取
    res.attrs["total_growth"] = total_growth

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

    # 防御性 NaN 检查
    if np.isnan(f_p):
        logger.warning("短期食品预测为 NaN，替换为 0")
        f_p = 0.0
    if np.isnan(nf_p):
        logger.warning("短期非食品预测为 NaN，替换为 0")
        nf_p = 0.0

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

        # 从模型对象提取训练时实际使用的 exog 列名
        # 避免预测时动态拼列名与训练时不匹配（如 spring 因子缺列导致 shape 不一致）
        model_exog_names = getattr(model.model, "exog_names", None)
        if model_exog_names is not None:
            exog_cols = [c for c in model_exog_names if c in exog_fut.columns]
            if len(exog_cols) != len(model_exog_names):
                # 预测数据缺列 → 补 NaN 列（对齐 shape，statsmodels 需要严格匹配）
                missing = set(model_exog_names) - set(exog_fut.columns)
                logger.warning(
                    "%s: 预测 exog 缺列 %s，补为 NaN（模型需要 %d 列，exog_fut 有 %d 列匹配）",
                    endog_col,
                    missing,
                    len(model_exog_names),
                    len(exog_cols),
                )
                result[endog_col] = np.nan
                continue
        else:
            # 回退：旧模型无 exog_names 属性，按原逻辑动态拼装
            exog_cols = [c for c in spring_cols + [exog_col] if c in exog_fut.columns]
            if not exog_cols:
                result[endog_col] = np.nan
                continue

        try:
            pred = model.get_forecast(steps, exog=exog_fut[exog_cols]).predicted_mean
            result[endog_col] = pred.values
        except Exception:
            logger.exception("Unexpected error in forecaster")

            result[endog_col] = np.nan

    return result


def sub_synthesis_forecast(
    sub_pred: pd.DataFrame,
    sub_weights: dict,
    food_weight_total: float,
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
        食品在 CPI 中的总权重（%），由调用方从 self.food_weight 计算后显式传入
    nonfood_pred : pd.Series, optional
        非食品环比预测值，不传时使用 0

    Returns
    -------
    pd.DataFrame
        含 food_ring, cpi_ring 列，index 与 sub_pred 一致
    """
    # 防御：food_weight_total 无效时使用默认值 30.0
    if not isinstance(food_weight_total, (int, float)) or np.isnan(food_weight_total) or food_weight_total <= 0:
        logger.warning("food_weight_total 无效 (%.4f)，使用默认值 30.0", food_weight_total)
        food_weight_total = 30.0

    result = pd.DataFrame(index=sub_pred.index)
    result["food_ring"] = 0.0

    # 仅保留有预测值的子项权重，避免有权重但无预测值时稀释归一化
    # 同时排除整列为 NaN 的子项（模型训练失败导致），防止 NaN 传播到 food_ring
    effective_weights = {
        col: w for col, w in sub_weights.items() if col in sub_pred.columns and not sub_pred[col].isna().all()
    }
    skipped = {
        col: w
        for col, w in sub_weights.items()
        if col not in sub_pred.columns or (col in sub_pred.columns and sub_pred[col].isna().all())
    }
    if skipped:
        logger.warning(
            "以下子项有权重但无有效预测值（缺失或全NaN），已从合成中排除: %s",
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
        # 防御性 NaN 处理：nonfood_pred 含 NaN 时用 0 替代
        if hasattr(nonfood_pred, "isna") and nonfood_pred.isna().any():
            logger.warning("非食品预测含 %d 个 NaN，已替换为 0", nonfood_pred.isna().sum())
            nonfood_pred = nonfood_pred.copy()
            nonfood_pred = nonfood_pred.fillna(0.0)
        result["cpi_ring"] = result["food_ring"] * fw + nonfood_pred * (1 - fw)
    else:
        result["cpi_ring"] = result["food_ring"] * fw

    return result


# ═══════════════════════════════════════════════════════════════
#  Hybrid 混合预测
# ═══════════════════════════════════════════════════════════════


def forecast_sub_items_hybrid(
    hybrid_models: dict,
    model_types: dict,
    steps: int,
    exog_fut: pd.DataFrame = None,
    sub_endog_map: dict = None,
) -> pd.DataFrame:
    """混合预测：按 model_type 分别调 SARIMAX get_forecast / HW forecast。

    Parameters
    ----------
    hybrid_models : dict
        {endog_col: SARIMAXResultsWrapper | HoltWintersResults | None}
    model_types : dict
        {endog_col: "sarimax" | "hw"}
    steps : int
        预测步数
    exog_fut : pd.DataFrame, optional
        未来外生变量（SARIMAX 子项需要）
    sub_endog_map : dict, optional
        {endog_col: exog_col}，默认使用 config.SUB_ENDOG_MAP

    Returns
    -------
    pd.DataFrame
        index 为 0..steps-1，列为各 endog_col
    """
    from .config import SUB_ENDOG_MAP as _MAP

    if sub_endog_map is None:
        sub_endog_map = _MAP

    spring_cols = ["spring_pre", "spring_dur", "spring_post"]
    result = pd.DataFrame(index=range(steps))

    for endog_col, model in hybrid_models.items():
        if model is None:
            result[endog_col] = np.nan
            continue

        model_type = model_types.get(endog_col, "hw")

        if model_type == "sarimax":
            # SARIMAX 需要外生变量
            exog_col = sub_endog_map.get(endog_col)
            if exog_col is None or exog_fut is None:
                result[endog_col] = np.nan
                continue

            # 外生变量列名回退
            resolved_exog = exog_col
            if exog_col not in exog_fut.columns:
                from .config import SUB_EXOG_FALLBACK

                fallback = SUB_EXOG_FALLBACK.get(exog_col)
                if fallback and fallback in exog_fut.columns:
                    resolved_exog = fallback
                else:
                    result[endog_col] = np.nan
                    continue

            # 从模型对象提取训练时实际使用的 exog 列名（避免动态拼列名 shape 不匹配）
            model_exog_names = getattr(model.model, "exog_names", None)
            if model_exog_names is not None:
                exog_cols = [c for c in model_exog_names if c in exog_fut.columns]
                if len(exog_cols) != len(model_exog_names):
                    missing = set(model_exog_names) - set(exog_fut.columns)
                    logger.warning(
                        "hybrid %s: 预测 exog 缺列 %s，跳过",
                        endog_col,
                        missing,
                    )
                    result[endog_col] = np.nan
                    continue
            else:
                # 回退：旧模型无 exog_names
                exog_cols = [c for c in spring_cols + [resolved_exog] if c in exog_fut.columns]
                if not exog_cols:
                    result[endog_col] = np.nan
                    continue

            try:
                pred = model.get_forecast(steps, exog=exog_fut[exog_cols]).predicted_mean
                result[endog_col] = pred.values
            except Exception as e:
                logger.warning("forecast_sub_items_hybrid: %s SARIMAX 预测失败: %s", endog_col, e)
                result[endog_col] = np.nan

        elif model_type == "hw":
            # HW 无需外生变量
            try:
                pred = model.forecast(steps)
                result[endog_col] = pred.values
            except Exception as e:
                logger.warning("forecast_sub_items_hybrid: %s HW 预测失败: %s", endog_col, e)
                result[endog_col] = np.nan

        else:
            logger.warning("forecast_sub_items_hybrid: %s 未知 model_type=%s", endog_col, model_type)
            result[endog_col] = np.nan

    return result


# ═══════════════════════════════════════════════════════════════
#  分阶段预测
# ═══════════════════════════════════════════════════════════════


def forecast_staged_cpi(
    staged_models: dict,
    fusion_weights: dict,
    food_weight: pd.Series,
    steps: int,
    exog_fut: pd.DataFrame,
    data: pd.DataFrame,
) -> pd.DataFrame:
    """分阶段CPI预测：长窗口+短窗口模型独立预测，RMSE倒数加权融合。

    Parameters
    ----------
    staged_models : dict
        train_staged_models 的返回值
    fusion_weights : dict
        compute_staged_fusion_weights 的返回值
    food_weight : pd.Series
        食品权重序列
    steps : int
        预测步数
    exog_fut : pd.DataFrame
        未来外生变量（index 为预测日期）
    data : pd.DataFrame
        历史数据（用于计算同比）

    Returns
    -------
    pd.DataFrame
        含 food_ring, nonfood_ring, cpi_ring, lower, upper, cpi_yoy 列
    """
    long_food = staged_models["model_long_food"]
    long_nf = staged_models["model_long_nonfood"]
    short_food = staged_models["model_short_food"]
    short_nf = staged_models["model_short_nonfood"]
    long_exog = staged_models["long_exog_cols"]
    short_exog = staged_models["short_exog_cols"]

    alpha_long = fusion_weights["alpha_long"]
    alpha_short = fusion_weights["alpha_short"]

    w_raw = food_weight.iloc[-12:].dropna()
    w = w_raw.mean() / 100 if len(w_raw) > 0 else 0.30
    z = 1.96

    fut_idx = exog_fut.index[:steps]

    # ── 长窗口预测 ──
    long_food_exog_fut = exog_fut.iloc[:steps][[c for c in long_exog["food"] if c in exog_fut.columns]]
    long_nf_exog_fut = exog_fut.iloc[:steps][[c for c in long_exog["nonfood"] if c in exog_fut.columns]]

    if long_food is not None and len(long_food_exog_fut.columns) > 0:
        lf_raw = long_food.get_forecast(steps, exog=long_food_exog_fut)
        lf_pred = pd.Series(lf_raw.predicted_mean.values[:steps], index=fut_idx)
        try:
            lf_se = pd.Series(lf_raw.summary_frame().iloc[:steps, 1].values, index=fut_idx)
        except Exception:
            logger.exception("Unexpected error in forecaster")

            lf_se = pd.Series(0.0, index=fut_idx)
    else:
        lf_pred = pd.Series(0.0, index=fut_idx)
        lf_se = pd.Series(0.0, index=fut_idx)

    if long_nf is not None and len(long_nf_exog_fut.columns) > 0:
        lnf_raw = long_nf.get_forecast(steps, exog=long_nf_exog_fut)
        lnf_pred = pd.Series(lnf_raw.predicted_mean.values[:steps], index=fut_idx)
        try:
            lnf_se = pd.Series(lnf_raw.summary_frame().iloc[:steps, 1].values, index=fut_idx)
        except Exception:
            logger.exception("Unexpected error in forecaster")

            lnf_se = pd.Series(0.0, index=fut_idx)
    else:
        lnf_pred = pd.Series(0.0, index=fut_idx)
        lnf_se = pd.Series(0.0, index=fut_idx)

    long_cpi = lf_pred * w + lnf_pred * (1 - w)
    long_se = np.sqrt((w * lf_se.values) ** 2 + ((1 - w) * lnf_se.values) ** 2)

    # ── 短窗口预测 ──
    short_food_exog_fut = exog_fut.iloc[:steps][[c for c in short_exog["food"] if c in exog_fut.columns]]
    short_nf_exog_fut = exog_fut.iloc[:steps][[c for c in short_exog["nonfood"] if c in exog_fut.columns]]

    if short_food is not None and len(short_food_exog_fut.columns) > 0:
        sf_raw = short_food.get_forecast(steps, exog=short_food_exog_fut)
        sf_pred = pd.Series(sf_raw.predicted_mean.values[:steps], index=fut_idx)
        try:
            sf_se = pd.Series(sf_raw.summary_frame().iloc[:steps, 1].values, index=fut_idx)
        except Exception:
            logger.exception("Unexpected error in forecaster")

            sf_se = pd.Series(0.0, index=fut_idx)
    else:
        sf_pred = pd.Series(0.0, index=fut_idx)
        sf_se = pd.Series(0.0, index=fut_idx)

    if short_nf is not None and len(short_nf_exog_fut.columns) > 0:
        snf_raw = short_nf.get_forecast(steps, exog=short_nf_exog_fut)
        snf_pred = pd.Series(snf_raw.predicted_mean.values[:steps], index=fut_idx)
        try:
            snf_se = pd.Series(snf_raw.summary_frame().iloc[:steps, 1].values, index=fut_idx)
        except Exception:
            logger.exception("Unexpected error in forecaster")

            snf_se = pd.Series(0.0, index=fut_idx)
    else:
        snf_pred = pd.Series(0.0, index=fut_idx)
        snf_se = pd.Series(0.0, index=fut_idx)

    short_cpi = sf_pred * w + snf_pred * (1 - w)
    short_se = np.sqrt((w * sf_se.values) ** 2 + ((1 - w) * snf_se.values) ** 2)

    # ── 加权融合 ──
    # 防御性 NaN 处理：当某窗口预测全为 NaN（模型训练失败）时，降级为仅用另一窗口
    lf_is_nan = lf_pred.isna().all()
    sf_is_nan = sf_pred.isna().all()
    lnf_is_nan = lnf_pred.isna().all()
    snf_is_nan = snf_pred.isna().all()

    if lf_is_nan and sf_is_nan:
        logger.warning("长窗口和短窗口食品预测均为 NaN，food_ring 将置 0")
    if lnf_is_nan and snf_is_nan:
        logger.warning("长窗口和短窗口非食品预测均为 NaN，nonfood_ring 将置 0")

    res = pd.DataFrame(index=fut_idx)
    # food_ring: 仅用有效窗口加权
    if lf_is_nan and not sf_is_nan:
        res["food_ring"] = sf_pred.values
    elif sf_is_nan and not lf_is_nan:
        res["food_ring"] = lf_pred.values
    elif not lf_is_nan and not sf_is_nan:
        res["food_ring"] = lf_pred.values * alpha_long + sf_pred.values * alpha_short
    else:
        res["food_ring"] = 0.0

    # nonfood_ring: 仅用有效窗口加权
    if lnf_is_nan and not snf_is_nan:
        res["nonfood_ring"] = snf_pred.values
    elif snf_is_nan and not lnf_is_nan:
        res["nonfood_ring"] = lnf_pred.values
    elif not lnf_is_nan and not snf_is_nan:
        res["nonfood_ring"] = lnf_pred.values * alpha_long + snf_pred.values * alpha_short
    else:
        res["nonfood_ring"] = 0.0

    # cpi_ring: 仅用有效窗口加权
    long_cpi_nan = long_cpi.isna().all()
    short_cpi_nan = short_cpi.isna().all()
    if long_cpi_nan and not short_cpi_nan:
        res["cpi_ring"] = short_cpi.values
    elif short_cpi_nan and not long_cpi_nan:
        res["cpi_ring"] = long_cpi.values
    elif not long_cpi_nan and not short_cpi_nan:
        res["cpi_ring"] = long_cpi.values * alpha_long + short_cpi.values * alpha_short
    else:
        res["cpi_ring"] = 0.0

    # 置信区间：方差加权合成（仅用有效窗口的标准误）
    if long_cpi_nan and not short_cpi_nan:
        combined_se = short_se
    elif short_cpi_nan and not long_cpi_nan:
        combined_se = long_se
    elif not long_cpi_nan and not short_cpi_nan:
        combined_se = np.sqrt((alpha_long * long_se) ** 2 + (alpha_short * short_se) ** 2)
    else:
        combined_se = np.zeros(steps)
    res["lower"] = res["cpi_ring"] - z * combined_se
    res["upper"] = res["cpi_ring"] + z * combined_se

    # 同比
    hist_ring = data["cpi_ring"].dropna().iloc[-11:].values
    res["cpi_yoy"] = _compute_cpi_yoy(res["cpi_ring"], hist_ring, steps)

    # 全年累计涨幅：NaN-safe
    ring_vals = res["cpi_ring"].values
    ring_vals_clean = np.where(np.isnan(ring_vals), 0.0, ring_vals)
    total_growth = (np.prod(1 + ring_vals_clean / 100) - 1) * 100

    logger.info("分阶段预测完成")
    logger.info("   预测期：%s 至 %s", res.index.min().date(), res.index.max().date())
    logger.info("   融合权重：长窗口 α=%.3f  短窗口 α=%.3f", alpha_long, alpha_short)
    logger.info("   全年CPI环比连乘累计涨幅：%.2f%%", total_growth)
    logger.info("   年末CPI同比预测：%.2f%%", res["cpi_yoy"].iloc[-1])

    # 将 total_growth 存入 DataFrame.attrs 供调用方提取
    res.attrs["total_growth"] = total_growth

    return res
