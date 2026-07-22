"""Holt-Winters 指数平滑 — 食品子项训练/预测/评估模块。

替代 SARIMAX 子项建模，解决 SARIMAX 收敛失败率 ~40% 的问题。
HW 无需外生变量，预测简化为 model.forecast(steps)。
"""

import logging
import time
from itertools import product

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from .config import SUB_HW_DEFAULT_PARAMS

logger = logging.getLogger(__name__)


def export_sub_item_predictions(hw_models, steps, index=None):
    """导出子项预测结果为 DataFrame，供前端/日志消费。

    Parameters
    ----------
    hw_models : dict[str, HoltWintersResults | None]
    steps : int
    index : pd.Index, optional

    Returns
    -------
    pd.DataFrame
        列为 endog_col，index 为给定 index 或 range(steps)
    """
    result = forecast_sub_items_hw(hw_models, steps)
    if index is not None:
        result.index = index[:steps]
    return result


def train_single_hw(train_dt, endog_col, params):
    """训练单个子项的 Holt-Winters 模型。

    Parameters
    ----------
    train_dt : pd.DataFrame
        训练数据（含 endog_col 列）
    endog_col : str
        内生变量列名（如 "food_oil_ring"）
    params : dict
        HW 参数 {trend, seasonal, damped_trend, use_boxcox, seasonal_periods}

    Returns
    -------
    HoltWintersResults | None
        成功返回训练好的模型，失败返回 None
    """
    if endog_col not in train_dt.columns:
        logger.warning("train_single_hw: 列 %s 不存在，跳过", endog_col)
        return None

    endog = train_dt[endog_col].dropna()
    if len(endog) < 24:
        logger.warning("train_single_hw: %s 有效数据点 %d < 24，跳过", endog_col, len(endog))
        return None

    t0 = time.time()
    try:
        model = ExponentialSmoothing(
            endog,
            trend=params.get("trend"),
            seasonal=params.get("seasonal"),
            seasonal_periods=params.get("seasonal_periods", 12),
            damped_trend=params.get("damped_trend", False),
            use_boxcox=params.get("use_boxcox", False),
        ).fit()
        elapsed = time.time() - t0
        logger.info(
            "HW 训练完成 %s: AIC=%.2f BIC=%.2f 数据点=%d 耗时=%.1fs",
            endog_col,
            model.aic,
            model.bic,
            len(endog),
            elapsed,
        )
        return model
    except Exception as e:
        logger.warning("train_single_hw: %s 训练失败: %s", endog_col, e)
        return None


def train_sub_models_hw(data, sub_endog_list, hw_params):
    """批量训练所有食品子项的 HW 模型。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的全量数据
    sub_endog_list : list[str]
        子项内生变量列名列表（SUB_ENDOG_MAP.keys()）
    hw_params : dict
        {endog_col: {trend, seasonal, ...}}，缺参数时用默认值

    Returns
    -------
    dict[str, HoltWintersResults | None]
        {endog_col: model_or_none}
    """
    models = {}
    for endog_col in sub_endog_list:
        if endog_col not in data.columns:
            logger.info("train_sub_models_hw: 跳过 %s（数据中不存在该列）", endog_col)
            models[endog_col] = None
            continue

        params = hw_params.get(endog_col, dict(SUB_HW_DEFAULT_PARAMS))
        models[endog_col] = train_single_hw(data, endog_col, params)

    success_count = sum(1 for m in models.values() if m is not None)
    logger.info("HW 子项模型训练完成: %d/%d 成功", success_count, len(sub_endog_list))
    # 列出失败的子项
    failed = [k for k, v in models.items() if v is None]
    if failed:
        logger.warning("HW 训练失败的子项 (%d): %s", len(failed), ", ".join(failed))
    # 列出成功的子项及 AIC/BIC
    for endog_col, model in models.items():
        if model is not None:
            logger.info(
                "  %-20s | AIC=%.2f BIC=%.2f | 数据点=%d",
                endog_col,
                model.aic,
                model.bic,
                len(model.fittedvalues) if hasattr(model, "fittedvalues") else 0,
            )
    return models


def forecast_sub_items_hw(hw_models, steps):
    """用 HW 模型对未来进行多步预测（无需外生变量）。

    Parameters
    ----------
    hw_models : dict[str, HoltWintersResults | None]
        {endog_col: model}
    steps : int
        预测步数

    Returns
    -------
    pd.DataFrame
        列为 endog_col，index 为 0..steps-1，值为环比预测值
    """
    result = pd.DataFrame(index=range(steps))
    for endog_col, model in hw_models.items():
        if model is None:
            result[endog_col] = np.nan
            continue
        try:
            pred = model.forecast(steps)
            result[endog_col] = pred.values
        except Exception as e:
            logger.warning("forecast_sub_items_hw: %s 预测失败: %s", endog_col, e)
            result[endog_col] = np.nan
    return result


def grid_search_hw_params(data, endog_col, param_grid):
    """对单个子项进行 HW 参数网格搜索（BIC 最小化）。

    Parameters
    ----------
    data : pd.DataFrame
        全量数据
    endog_col : str
        内生变量列名
    param_grid : dict
        如 {"trend": ["add", None], "damped_trend": [True, False], ...}

    Returns
    -------
    dict
        {trend, seasonal, damped_trend, use_boxcox, seasonal_periods, bic, aic}
    """
    if endog_col not in data.columns:
        logger.warning("grid_search_hw_params: 列 %s 不存在", endog_col)
        return dict(SUB_HW_DEFAULT_PARAMS)

    endog = data[endog_col].dropna()
    if len(endog) < 24:
        logger.warning("grid_search_hw_params: %s 有效数据点 %d < 24，使用默认参数", endog_col, len(endog))
        return dict(SUB_HW_DEFAULT_PARAMS)

    # 构建所有参数组合
    keys = [k for k in param_grid if k != "seasonal_periods"]
    values = [param_grid[k] for k in keys]
    combinations = list(product(*values))

    best_result = None
    best_bic = np.inf

    logger.info("grid_search_hw_params: %s 开始搜索 %d 种组合", endog_col, len(combinations))

    for combo in combinations:
        params = dict(zip(keys, combo, strict=True))
        params["seasonal_periods"] = 12
        try:
            model = ExponentialSmoothing(
                endog,
                trend=params.get("trend"),
                seasonal=params.get("seasonal"),
                seasonal_periods=12,
                damped_trend=params.get("damped_trend", False),
                use_boxcox=params.get("use_boxcox", False),
            ).fit()
            if model.bic < best_bic:
                best_bic = model.bic
                best_result = {
                    "trend": params.get("trend"),
                    "seasonal": params.get("seasonal"),
                    "damped_trend": params.get("damped_trend", False),
                    "use_boxcox": params.get("use_boxcox", False),
                    "seasonal_periods": 12,
                    "bic": model.bic,
                    "aic": model.aic,
                }
        except Exception as e:
            logger.exception("Unexpected error in hw_subitem")

            continue

    if best_result is None:
        logger.warning("grid_search_hw_params: %s 所有组合均失败，使用默认参数", endog_col)
        return dict(SUB_HW_DEFAULT_PARAMS)

    logger.info(
        "grid_search_hw_params: %s 最优 BIC=%.2f, trend=%s, seasonal=%s, damped=%s",
        endog_col,
        best_result["bic"],
        best_result["trend"],
        best_result["seasonal"],
        best_result["damped_trend"],
    )
    return best_result


def eval_sub_items_hw(data, hw_models, start, end, sub_endog_list=None):
    """对 HW 子项模型进行滚动 1 步前瞻回溯评估。

    对评估区间内的每个月：
    1. 用 t-1 之前最多 132 个月数据训练 HW
    2. forecast(1) 预测当月
    3. 对比实际值

    Parameters
    ----------
    data : pd.DataFrame
        全量数据（含子项环比列）
    hw_models : dict[str, HoltWintersResults | None]
        已训练的 HW 模型（用于提取参数配置）
    start : str
        评估起始日期
    end : str
        评估结束日期
    sub_endog_list : list[str], optional
        要评估的子项列名列表，默认使用 hw_models.keys()

    Returns
    -------
    pd.DataFrame
        列: [子项, RMSE, 方向胜率, 有效预测数]
    """
    if sub_endog_list is None:
        sub_endog_list = list(hw_models.keys())

    start_dt = pd.Timestamp(start)
    end_dt = pd.Timestamp(end)

    results = []
    for endog_col in sub_endog_list:
        if endog_col not in data.columns:
            logger.warning("eval_sub_items_hw: 跳过 %s（数据中不存在）", endog_col)
            continue

        model = hw_models.get(endog_col)
        if model is None:
            logger.info("eval_sub_items_hw: %s 无已训练模型，使用默认参数", endog_col)
            params = dict(SUB_HW_DEFAULT_PARAMS)
        else:
            # 从已有模型提取参数用于滚动训练
            params = {
                "trend": getattr(model.model, "trend", "add"),
                "seasonal": getattr(model.model, "seasonal", "add"),
                "seasonal_periods": getattr(model.model, "seasonal_periods", 12),
                "damped_trend": getattr(model.model, "damped_trend", False),
                "use_boxcox": getattr(model.model, "use_boxcox", False),
            }

        preds = []
        actuals = []

        # 评估区间内逐月滚动
        date_range = pd.date_range(start=start_dt, end=end_dt, freq="MS")
        for dt in date_range:
            # 用 dt 之前的数据训练
            train_data = data.loc[: dt - pd.DateOffset(months=1)]
            if len(train_data) < 24:
                continue

            # 取最近 132 个月（11 年）用于训练
            train_data = train_data.iloc[-132:]

            single_model = train_single_hw(train_data, endog_col, params)
            if single_model is None:
                continue

            try:
                pred_val = single_model.forecast(1).values[0]
            except Exception as e:
                logger.exception("Unexpected error in hw_subitem")

                continue

            if dt in data.index:
                actual_val = data.loc[dt, endog_col]
                if not np.isnan(actual_val) and not np.isnan(pred_val):
                    preds.append(pred_val)
                    actuals.append(actual_val)

        valid_count = len(preds)
        if valid_count == 0:
            results.append(
                {
                    "子项": endog_col,
                    "RMSE": np.nan,
                    "方向胜率": np.nan,
                    "有效预测数": 0,
                }
            )
            continue

        # 计算 RMSE
        errors = np.array(preds) - np.array(actuals)
        rmse = np.sqrt(np.mean(errors**2))

        # 计算方向胜率
        pred_signs = np.sign(np.array(preds))
        actual_signs = np.sign(np.array(actuals))
        direction_accuracy = np.mean(pred_signs == actual_signs)

        results.append(
            {
                "子项": endog_col,
                "RMSE": round(rmse, 4),
                "方向胜率": round(direction_accuracy, 4),
                "有效预测数": valid_count,
            }
        )

        logger.info(
            "eval_sub_items_hw: %s RMSE=%.4f 方向胜率=%.2f%% 有效点=%d",
            endog_col,
            rmse,
            direction_accuracy * 100,
            valid_count,
        )

    # 汇总日志
    valid_results = [r for r in results if r["有效预测数"] > 0]
    if valid_results:
        avg_rmse = np.mean([r["RMSE"] for r in valid_results if not np.isnan(r["RMSE"])])
        avg_da = np.mean([r["方向胜率"] for r in valid_results if not np.isnan(r["方向胜率"])])
        logger.info(
            "HW 回溯评估汇总: %d/%d 子项有效, 平均 RMSE=%.4f, 平均方向胜率=%.2f%%",
            len(valid_results),
            len(results),
            avg_rmse,
            avg_da * 100,
        )
    else:
        logger.warning("HW 回溯评估: 无有效结果")

    return pd.DataFrame(results)
