"""SARIMAX 模型训练模块"""

import itertools
import logging

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

logger = logging.getLogger(__name__)


def train_single_sarimax(
    train_dt: pd.DataFrame,
    exog_cols: list,
    params: dict,
    is_food: bool = True,
    endog_col: str = None,
) -> SARIMAX | None:
    """训练单个 SARIMAX 模型。

    Parameters
    ----------
    train_dt : pd.DataFrame
        训练数据（须包含内生变量 food_ring 或 non_food_ring 及外生变量列）
    exog_cols : list[str]
        外生变量列名列表
    params : dict
        SARIMAX 参数，包含 order 和 seasonal_order 键
    is_food : bool
        True=食品CPI模型，False=非食品CPI模型（当 endog_col 为 None 时生效）
    endog_col : str, optional
        内生变量列名，传值时优先使用，忽略 is_food

    Returns
    -------
    SARIMAXResultsWrapper or None
        训练好的模型对象，失败时返回 None
    """
    exog = train_dt[exog_cols].dropna()
    if endog_col:
        endog = train_dt.loc[exog.index, endog_col]
    else:
        endog = train_dt.loc[exog.index, "food_ring" if is_food else "non_food_ring"]

    try:
        return SARIMAX(
            endog,
            exog=exog,
            order=params["order"],
            seasonal_order=params["seasonal_order"],
            enforce_stationarity=True,
            enforce_invertibility=True,
        ).fit(disp=False, maxiter=2000)
    except Exception as e:
        logger.warning("   模型训练失败: %s", e)
        return None


def train_long_models(
    data: pd.DataFrame,
    food_exog: list,
    nonfood_exog: list,
    long_params: dict,
    train_window_months: int | None = None,
    end_date=None,
) -> tuple:
    """训练长期CPI预测模型（食品+非食品）。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    food_exog : list[str]
        食品模型的外生变量列名
    nonfood_exog : list[str]
        非食品模型的外生变量列名
    long_params : dict
        长期模型参数，含 food 和 nonfood 键
    train_window_months : int or None
        训练窗口月数，None 表示用全部历史数据
    end_date : str or pd.Timestamp, optional
        训练截止日期，None 表示用数据最后日期

    Returns
    -------
    tuple
        (model_food, model_nonfood, train_end_date)
        - model_food: 食品CPI SARIMAX 模型
        - model_nonfood: 非食品CPI SARIMAX 模型
        - train_end_date: 训练数据的最后有效日期
    """
    if train_window_months:
        full_end = pd.Timestamp(end_date) if end_date else data.index[-1]
        start_ts = full_end - pd.DateOffset(months=train_window_months)
        train_dt = data.loc[start_ts:full_end]
    else:
        train_dt = data.loc[:end_date]

    logger.info("训练长期预测模型")
    logger.info(
        "   训练数据范围：%s 至 %s（共 %d 个月）",
        train_dt.index.min().date(),
        train_dt.index.max().date(),
        len(train_dt),
    )

    cpi_dates = train_dt["cpi_ring"].dropna().index
    train_end_date = cpi_dates.max() if len(cpi_dates) > 0 else train_dt.index.max()

    model_food = train_single_sarimax(train_dt, food_exog, long_params["food"], True)
    model_nonfood = train_single_sarimax(train_dt, nonfood_exog, long_params["nonfood"], False)

    logger.info("长期模型训练完成")
    extract_coefficients(model_food, "食品CPI模型")
    extract_coefficients(model_nonfood, "非食品CPI模型")

    return model_food, model_nonfood, train_end_date


def extract_coefficients(model, model_name: str = None) -> pd.DataFrame:
    """提取并打印 SARIMAX 模型系数。

    Parameters
    ----------
    model : SARIMAXResultsWrapper
        已训练的模型
    model_name : str, optional
        模型名称，用于打印标题

    Returns
    -------
    pd.DataFrame
        包含系数值、标准差、P值、显著性标记的 DataFrame
    """
    if model is None:
        return pd.DataFrame()

    coef_df = pd.DataFrame({"系数值": model.params, "标准差": model.bse, "P值": model.pvalues})
    coef_df["显著性"] = ""
    coef_df.loc[coef_df["P值"] < 0.001, "显著性"] = "***"
    coef_df.loc[(coef_df["P值"] >= 0.001) & (coef_df["P值"] < 0.01), "显著性"] = "**"
    coef_df.loc[(coef_df["P值"] >= 0.01) & (coef_df["P值"] < 0.05), "显著性"] = "*"

    if model_name:
        logger.info("%s系数：", model_name)
        logger.info(coef_df.round(4).to_string())

    return coef_df


def grid_search_order(
    train_dt: pd.DataFrame,
    endog_col: str,
    exog_cols: list,
    p_range: tuple = (1, 2),
    d_range: tuple = (0, 1),
    q_range: tuple = (0, 2),
    P_range: tuple = (0, 1),
    D_range: tuple = (0, 1),
    Q_range: tuple = (0, 1),
    s: int = 12,
) -> dict:
    """对指定内生变量执行 SARIMAX order 网格搜索，以 BIC 最小为最优。

    Parameters
    ----------
    train_dt : pd.DataFrame
        训练数据，须包含 endog_col 和 exog_cols
    endog_col : str
        内生变量列名
    exog_cols : list[str]
        外生变量列名列表
    p_range, d_range, q_range : tuple
        ARIMA 阶数范围，(start, end) 闭区间
    P_range, D_range, Q_range : tuple
        季节阶数范围
    s : int
        季节周期，默认 12

    Returns
    -------
    dict
        {order, seasonal_order, bic, aic, ...}
    """
    best_bic = float("inf")
    best_order = None
    best_seasonal = None
    best_aic = None
    n_success = 0

    ps = list(range(p_range[0], p_range[1] + 1))
    ds = list(range(d_range[0], d_range[1] + 1))
    qs = list(range(q_range[0], q_range[1] + 1))
    Ps = list(range(P_range[0], P_range[1] + 1))
    Ds = list(range(D_range[0], D_range[1] + 1))
    Qs = list(range(Q_range[0], Q_range[1] + 1))

    combos = list(itertools.product(ps, ds, qs, Ps, Ds, Qs))
    total = len(combos)
    logger.info(
        "  网格搜索: %s | %d 个组合 (p∈%s d∈%s q∈%s P∈%s D∈%s Q∈%s s=%d)", endog_col, total, ps, ds, qs, Ps, Ds, Qs, s
    )

    exog = train_dt[exog_cols].dropna()
    endog = train_dt.loc[exog.index, endog_col]

    for i, (p, d, q, P, D, Q) in enumerate(combos):
        order = (p, d, q)
        seasonal_order = (P, D, Q, s)
        try:
            model = SARIMAX(
                endog,
                exog=exog,
                order=order,
                seasonal_order=seasonal_order,
                enforce_stationarity=True,
                enforce_invertibility=True,
            ).fit(disp=False, maxiter=2000)
            n_success += 1
            if model.bic < best_bic:
                best_bic = model.bic
                best_aic = model.aic
                best_order = order
                best_seasonal = seasonal_order
        except Exception as e:
            logger.exception("Unexpected error in sarimax")

            pass

        if (i + 1) % 24 == 0 or i == total - 1:
            logger.info("    进度 %d/%d | 成功 %d | 当前最优 BIC=%.2f", i + 1, total, n_success, best_bic)

    result = {
        "endog_col": endog_col,
        "exog_cols": exog_cols,
        "order": best_order,
        "seasonal_order": best_seasonal,
        "bic": best_bic,
        "aic": best_aic if best_aic else float("inf"),
        "n_combos": total,
        "n_success": n_success,
    }
    if best_order:
        logger.info("  最优参数: order=%s seasonal=%s BIC=%.2f", best_order, best_seasonal, best_bic)
    else:
        logger.warning("  网格搜索失败：无有效模型")
    return result


def train_sub_models(
    data: pd.DataFrame,
    sub_orders: dict,
    sub_endog_map: dict,
    spring_cols: list = None,
) -> dict:
    """训练 6 个食品子项 SARIMAX 模型。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    sub_orders : dict
        {endog_col: {order, seasonal_order, ...}, ...}
    sub_endog_map : dict
        {endog_col: exog_col, ...}
    spring_cols : list, optional
        春节因子列名，默认 ["spring_pre", "spring_dur", "spring_post"]

    Returns
    -------
    dict
        {endog_col: SARIMAXResultsWrapper or None}
    """
    if spring_cols is None:
        spring_cols = ["spring_pre", "spring_dur", "spring_post"]

    from .config import SUB_EXOG_FALLBACK

    models = {}
    logger.info("训练食品子项 SARIMAX 模型：")

    for endog_col, exog_col in sub_endog_map.items():
        if endog_col not in data.columns:
            logger.warning("  跳过 %s: 数据中不存在", endog_col)
            models[endog_col] = None
            continue

        # 外生变量列名回退（如 veg28 → veg）
        resolved_exog = exog_col
        if exog_col not in data.columns:
            fallback = SUB_EXOG_FALLBACK.get(exog_col)
            if fallback and fallback in data.columns:
                logger.info("  外生变量 %s 不存在，回退至 %s", exog_col, fallback)
                resolved_exog = fallback
            else:
                logger.warning("  跳过 %s: 外生变量 %s 不存在", endog_col, exog_col)
                models[endog_col] = None
                continue

        order_info = sub_orders.get(endog_col, {})
        order = order_info.get("order")
        seasonal_order = order_info.get("seasonal_order")

        if not order or not seasonal_order:
            logger.warning("  跳过 %s: 无有效 order 参数", endog_col)
            models[endog_col] = None
            continue

        exog_cols = [c for c in spring_cols + [resolved_exog] if c in data.columns]
        logger.info("  %s ← %s | order=%s seasonal=%s", endog_col, exog_cols, order, seasonal_order)

        model = train_single_sarimax(
            data,
            exog_cols=exog_cols,
            params={"order": order, "seasonal_order": seasonal_order},
            endog_col=endog_col,
        )
        models[endog_col] = model
        if model:
            extract_coefficients(model, f"子项 {endog_col}")
        else:
            logger.warning("    训练失败")

    return models


def train_long_model_food_sub_exog(
    data: pd.DataFrame,
    sub_rolling_forecasts: pd.DataFrame,
    nonfood_exog: list,
    long_params: dict,
    train_window_months: int | None = None,
    end_date=None,
) -> tuple:
    """方案B：用子项滚动预测值作为 food_ring SARIMAX 的外生变量训练。

    核心理念（防泄漏）：
      1. 先用 t-1 之前数据训练子项模型，预测 t 时刻的子项环比
      2. 将这些预测值（非实际值）作为 food_ring 的外生变量
      3. 训练 food_ring SARIMAX 模型

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    sub_rolling_forecasts : pd.DataFrame
        generate_sub_item_forecasts 的返回值，列为各子项环比预测值
    nonfood_exog : list[str]
        非食品模型的外生变量列名
    long_params : dict
        长期模型参数
    train_window_months : int or None
        训练窗口月数
    end_date : str or pd.Timestamp, optional
        训练截止日期

    Returns
    -------
    tuple
        (model_food, model_nonfood, train_end_date, sub_exog_cols)
        sub_exog_cols: 食品模型使用的外生变量列名（子项预测值列），供预测阶段复用
    """
    if train_window_months:
        full_end = pd.Timestamp(end_date) if end_date else data.index[-1]
        start_ts = full_end - pd.DateOffset(months=train_window_months)
        train_dt = data.loc[start_ts:full_end]
    else:
        train_dt = data.loc[:end_date]

    logger.info("训练长期预测模型（方案B：子项外生变量）")
    logger.info(
        "   训练数据范围：%s 至 %s（共 %d 个月）",
        train_dt.index.min().date(),
        train_dt.index.max().date(),
        len(train_dt),
    )

    cpi_dates = train_dt["cpi_ring"].dropna().index
    train_end_date = cpi_dates.max() if len(cpi_dates) > 0 else train_dt.index.max()

    # 食品模型：以子项滚动预测值为外生变量
    sub_cols = [c for c in sub_rolling_forecasts.columns]
    common_idx = train_dt.index.intersection(sub_rolling_forecasts.index)
    train_dt_aligned = train_dt.loc[common_idx]
    sub_f_aligned = sub_rolling_forecasts.loc[common_idx]

    # 将子项预测值作为食品模型的外生变量
    train_with_exog = train_dt_aligned.copy()
    for col in sub_cols:
        train_with_exog[col] = sub_f_aligned[col]

    model_food = train_single_sarimax(train_with_exog, sub_cols, long_params["food"], True)
    model_nonfood = train_single_sarimax(train_dt, nonfood_exog, long_params["nonfood"], False)

    logger.info("长期模型训练完成（方案B）")
    extract_coefficients(model_food, "食品CPI模型（子项外生变量）")
    extract_coefficients(model_nonfood, "非食品CPI模型")

    return model_food, model_nonfood, train_end_date, sub_cols


def generate_sub_item_forecasts(
    data: pd.DataFrame,
    sub_orders: dict,
    sub_endog_map: dict,
    start: str = "2018-01-01",
    end: str = "2025-12-31",
) -> pd.DataFrame:
    """生成子项滚动预测值（用于方案B的外生变量）。

    对每个时间点 t，用 t-1 及之前的数据训练子项模型，预测 t 时刻的子项环比。
    避免使用 t 时刻的实际值（防止泄漏）。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    sub_orders : dict
        {endog_col: {order, seasonal_order, ...}, ...}
    sub_endog_map : dict
        {endog_col: exog_col, ...}
    start, end : str
        生成预测的日期范围

    Returns
    -------
    pd.DataFrame
        列名为 endog_col，值为滚动预测值（无实际值）
    """
    spring_cols = ["spring_pre", "spring_dur", "spring_post"]
    pred_dates = data.loc[start:end].index
    result = pd.DataFrame(index=pred_dates)

    from .config import SUB_EXOG_FALLBACK

    logger.info("生成子项滚动预测（用于方案B外生变量）：")

    for endog_col, exog_col in sub_endog_map.items():
        if endog_col not in data.columns:
            result[endog_col] = np.nan
            continue
        # 外生变量列名回退（如 veg28 → veg）
        resolved_exog = exog_col
        if exog_col not in data.columns:
            fallback = SUB_EXOG_FALLBACK.get(exog_col)
            if fallback and fallback in data.columns:
                logger.info("  外生变量 %s 不存在，回退至 %s", exog_col, fallback)
                resolved_exog = fallback
            else:
                result[endog_col] = np.nan
                continue

        order_info = sub_orders.get(endog_col, {})
        order = order_info.get("order")
        seasonal_order = order_info.get("seasonal_order")
        if not order or not seasonal_order:
            result[endog_col] = np.nan
            continue

        exog_cols = [c for c in spring_cols + [resolved_exog] if c in data.columns]

        pred_series = pd.Series(np.nan, index=pred_dates)
        for i, dt in enumerate(pred_dates):
            # 训练数据截止到 dt 的前一个月
            train_end = dt - pd.DateOffset(months=1)
            train_data = data.loc[:train_end].iloc[-132:]  # 最多132个月
            if len(train_data) < 24:
                continue

            # 训练子项模型
            model = train_single_sarimax(
                train_data,
                exog_cols=exog_cols,
                params={"order": order, "seasonal_order": seasonal_order},
                endog_col=endog_col,
            )
            if model is None:
                continue

            # 预测 dt 时刻（需要 dt 时刻的外生变量）
            if dt in data.index:
                exog_vec = data.loc[[dt], exog_cols]
                if exog_vec.isna().any().any():
                    continue
                try:
                    pred = model.get_forecast(1, exog=exog_vec).predicted_mean.iloc[0]
                    pred_series.loc[dt] = pred
                except Exception as e:
                    logger.exception("Unexpected error in sarimax")

                    continue

        result[endog_col] = pred_series
        valid_count = pred_series.notna().sum()
        logger.info("  %-20s | 有效预测 %d/%d", endog_col, valid_count, len(pred_dates))

    return result


# ═══════════════════════════════════════════════════════════════
#  分阶段训练（长窗口+短窗口模型独立训练）
# ═══════════════════════════════════════════════════════════════


def train_staged_models(
    data: pd.DataFrame,
    long_exog: dict,
    short_exog: dict,
    long_params: dict,
    short_cut_date: str = "2016-01-01",
    end_date=None,
) -> dict:
    """分阶段训练：长窗口模型 + 短窗口模型独立训练。

    核心理念：
      - 长窗口模型：用从2009年起就齐全的外生变量（crude, pmi, ppi_consumer, sow, pork, soi）
        训练窗口覆盖全部历史，捕捉长周期规律。
      - 短窗口模型：用从2016年起才齐全的外生变量（veg, crb, coal 等）
        训练窗口从2016年开始，零假数据。

    两个模型共用同一套 SARIMAX 参数，但用不同的外生变量子集和数据窗口。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据（含所有外生变量和 lag 列）
    long_exog : dict
        长窗口外生变量配置，含 food 和 nonfood 键
    short_exog : dict
        短窗口外生变量配置，含 food 和 nonfood 键
    long_params : dict
        SARIMAX 参数，含 food 和 nonfood 键
    short_cut_date : str
        短窗口起始日期，默认 "2016-01-01"
    end_date : str or pd.Timestamp, optional
        训练截止日期

    Returns
    -------
    dict
        {
            "model_long_food": SARIMAXResultsWrapper or None,
            "model_long_nonfood": SARIMAXResultsWrapper or None,
            "model_short_food": SARIMAXResultsWrapper or None,
            "model_short_nonfood": SARIMAXResultsWrapper or None,
            "train_end_date": pd.Timestamp,
            "long_exog_cols": dict,   # {food: [...], nonfood: [...]}
            "short_exog_cols": dict,  # {food: [...], nonfood: [...]}
        }
    """
    end_dt = pd.Timestamp(end_date) if end_date else data.index[-1]
    short_start = pd.Timestamp(short_cut_date)

    # ── 长窗口模型 ──
    long_train = data.loc[:end_dt]
    long_food_exog = [c for c in long_exog["food"] if c in long_train.columns]
    long_nonfood_exog = [c for c in long_exog["nonfood"] if c in long_train.columns]

    logger.info("=" * 60)
    logger.info("分阶段训练 — 长窗口模型")
    logger.info(
        "   数据范围：%s ~ %s（共 %d 个月）",
        long_train.index.min().date(),
        long_train.index.max().date(),
        len(long_train),
    )
    logger.info("   食品外生变量: %s", long_food_exog)
    logger.info("   非食品外生变量: %s", long_nonfood_exog)
    logger.info("=" * 60)

    cpi_dates = long_train["cpi_ring"].dropna().index
    train_end_date = cpi_dates.max() if len(cpi_dates) > 0 else long_train.index.max()

    model_long_food = train_single_sarimax(long_train, long_food_exog, long_params["food"], True)
    model_long_nonfood = train_single_sarimax(long_train, long_nonfood_exog, long_params["nonfood"], False)

    extract_coefficients(model_long_food, "长窗口食品CPI模型")
    extract_coefficients(model_long_nonfood, "长窗口非食品CPI模型")

    # ── 短窗口模型 ──
    if short_start < long_train.index.min():
        short_start = long_train.index.min()
    short_train = data.loc[short_start:end_dt]
    short_food_exog = [c for c in short_exog["food"] if c in short_train.columns]
    short_nonfood_exog = [c for c in short_exog["nonfood"] if c in short_train.columns]

    logger.info("=" * 60)
    logger.info("分阶段训练 — 短窗口模型")
    logger.info(
        "   数据范围：%s ~ %s（共 %d 个月）",
        short_train.index.min().date(),
        short_train.index.max().date(),
        len(short_train),
    )
    logger.info("   食品外生变量: %s", short_food_exog)
    logger.info("   非食品外生变量: %s", short_nonfood_exog)
    logger.info("=" * 60)

    model_short_food = train_single_sarimax(short_train, short_food_exog, long_params["food"], True)
    model_short_nonfood = train_single_sarimax(short_train, short_nonfood_exog, long_params["nonfood"], False)

    extract_coefficients(model_short_food, "短窗口食品CPI模型")
    extract_coefficients(model_short_nonfood, "短窗口非食品CPI模型")

    logger.info("分阶段训练完成")

    return {
        "model_long_food": model_long_food,
        "model_long_nonfood": model_long_nonfood,
        "model_short_food": model_short_food,
        "model_short_nonfood": model_short_nonfood,
        "train_end_date": train_end_date,
        "long_exog_cols": {"food": long_food_exog, "nonfood": long_nonfood_exog},
        "short_exog_cols": {"food": short_food_exog, "nonfood": short_nonfood_exog},
    }


def compute_staged_fusion_weights(
    data: pd.DataFrame,
    staged_models: dict,
    food_weight: pd.Series,
    eval_months: int = 36,
) -> dict:
    """基于回溯评估计算分阶段模型的融合权重（RMSE倒数加权）。

    对最近 eval_months 个月做滚动1步前瞻评估，计算每个模型的RMSE，
    然后用 RMSE 倒数归一化为融合权重。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    staged_models : dict
        train_staged_models 的返回值
    food_weight : pd.Series
        食品权重序列
    eval_months : int
        回溯评估月数，默认 36

    Returns
    -------
    dict
        {"alpha_long": float, "alpha_short": float, "rmse_long": float, "rmse_short": float}
    """
    import numpy as np

    long_food = staged_models["model_long_food"]
    long_nf = staged_models["model_long_nonfood"]
    short_food = staged_models["model_short_food"]
    short_nf = staged_models["model_short_nonfood"]
    long_exog = staged_models["long_exog_cols"]
    short_exog = staged_models["short_exog_cols"]

    # 评估区间：最近 eval_months 个月（但不超过短窗口起点）
    eval_end = data.index[-1]
    eval_start = eval_end - pd.DateOffset(months=eval_months)
    short_start = pd.Timestamp("2016-01-01")
    if eval_start < short_start:
        eval_start = short_start

    eval_dates = data.loc[eval_start:eval_end].index
    if len(eval_dates) < 12:
        logger.info("   回溯评估区间不足（%d 个月），使用等权重", len(eval_dates))
        return {"alpha_long": 0.5, "alpha_short": 0.5, "rmse_long": 0.0, "rmse_short": 0.0}

    actuals = []
    preds_long = []
    preds_short = []

    w_mean = food_weight.loc[:eval_end].iloc[-12:].mean() / 100

    for dt in eval_dates:
        actual = data.loc[dt, "cpi_ring"] if dt in data.index else None
        if actual is None or np.isnan(actual):
            continue

        # 长窗口预测
        try:
            lf_exog_vec = data.loc[[dt], long_exog["food"]]
            lnf_exog_vec = data.loc[[dt], long_exog["nonfood"]]
            if (
                not lf_exog_vec.isna().any().any()
                and not lnf_exog_vec.isna().any().any()
                and long_food is not None
                and long_nf is not None
            ):
                lf_p = long_food.get_forecast(1, exog=lf_exog_vec).predicted_mean.iloc[0]
                lnf_p = long_nf.get_forecast(1, exog=lnf_exog_vec).predicted_mean.iloc[0]
                pred_long = lf_p * w_mean + lnf_p * (1 - w_mean)
            else:
                pred_long = None
        except Exception as e:
            logger.exception("Unexpected error in sarimax")

            pred_long = None

        # 短窗口预测
        try:
            sf_exog_vec = data.loc[[dt], short_exog["food"]]
            snf_exog_vec = data.loc[[dt], short_exog["nonfood"]]
            if (
                not sf_exog_vec.isna().any().any()
                and not snf_exog_vec.isna().any().any()
                and short_food is not None
                and short_nf is not None
            ):
                sf_p = short_food.get_forecast(1, exog=sf_exog_vec).predicted_mean.iloc[0]
                snf_p = short_nf.get_forecast(1, exog=snf_exog_vec).predicted_mean.iloc[0]
                pred_short = sf_p * w_mean + snf_p * (1 - w_mean)
            else:
                pred_short = None
        except Exception as e:
            logger.exception("Unexpected error in sarimax")

            pred_short = None

        if pred_long is not None and pred_short is not None:
            actuals.append(actual)
            preds_long.append(pred_long)
            preds_short.append(pred_short)

    if len(actuals) < 6:
        logger.info("   有效评估点不足（%d 个），使用等权重", len(actuals))
        return {"alpha_long": 0.5, "alpha_short": 0.5, "rmse_long": 0.0, "rmse_short": 0.0}

    actuals = np.array(actuals)
    preds_long = np.array(preds_long)
    preds_short = np.array(preds_short)

    rmse_long = np.sqrt(np.mean((actuals - preds_long) ** 2))
    rmse_short = np.sqrt(np.mean((actuals - preds_short) ** 2))

    # RMSE 倒数加权
    inv_long = 1.0 / max(rmse_long, 1e-6)
    inv_short = 1.0 / max(rmse_short, 1e-6)
    total_inv = inv_long + inv_short
    alpha_long = inv_long / total_inv
    alpha_short = inv_short / total_inv

    logger.info("分阶段融合权重（回溯 %d 个月）：", len(actuals))
    logger.info("   长窗口 RMSE=%.4f → α=%.3f", rmse_long, alpha_long)
    logger.info("   短窗口 RMSE=%.4f → α=%.3f", rmse_short, alpha_short)

    return {
        "alpha_long": alpha_long,
        "alpha_short": alpha_short,
        "rmse_long": rmse_long,
        "rmse_short": rmse_short,
    }


# ═══════════════════════════════════════════════════════════════
#  Hybrid 混合训练：SARIMAX优先 + HW回退
# ═══════════════════════════════════════════════════════════════


def train_sub_models_hybrid(
    data: pd.DataFrame,
    sub_endog_map: dict,
    sub_best_orders: dict,
    hw_params: dict,
    spring_cols: list = None,
) -> tuple:
    """逐子项混合训练：先 SARIMAX，失败回退 HW。

    对每个食品子项：
    1. 如果 exog_col is None → 直接走 HW（无外生变量无法训练 SARIMAX）
    2. 否则调 train_single_sarimax，成功 → "sarimax"
    3. SARIMAX 返回 None → logger.info + 回退 train_single_hw

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的全量数据
    sub_endog_map : dict
        {endog_col: exog_col | None}
    sub_best_orders : dict
        {endog_col: {order, seasonal_order, ...}}
    hw_params : dict
        {endog_col: {trend, seasonal, seasonal_periods, ...}}
    spring_cols : list, optional
        春节因子列名，默认 ["spring_pre", "spring_dur", "spring_post"]

    Returns
    -------
    tuple[dict, dict]
        (models, model_types)
        - models: {endog_col: SARIMAXResultsWrapper | HoltWintersResults | None}
        - model_types: {endog_col: "sarimax" | "hw"}
    """
    from .config import SUB_EXOG_FALLBACK
    from .hw_subitem import train_single_hw

    if spring_cols is None:
        spring_cols = ["spring_pre", "spring_dur", "spring_post"]

    models = {}
    model_types = {}
    sarimax_count = 0
    hw_count = 0
    failed_count = 0

    logger.info("Hybrid 混合训练（SARIMAX优先 + HW回退）：")

    for endog_col, exog_col in sub_endog_map.items():
        if endog_col not in data.columns:
            logger.warning("  跳过 %s: 数据中不存在", endog_col)
            models[endog_col] = None
            model_types[endog_col] = "hw"
            failed_count += 1
            continue

        # ── 无外生变量 → 直接 HW ──
        if exog_col is None:
            logger.info("  %s: 无外生变量，直接 HW", endog_col)
            hw_model = train_single_hw(data, endog_col, hw_params.get(endog_col, {}))
            models[endog_col] = hw_model
            model_types[endog_col] = "hw"
            if hw_model is not None:
                hw_count += 1
            else:
                failed_count += 1
            continue

        # ── 外生变量列名回退 ──
        resolved_exog = exog_col
        if exog_col not in data.columns:
            fallback = SUB_EXOG_FALLBACK.get(exog_col)
            if fallback and fallback in data.columns:
                logger.info("  外生变量 %s 不存在，回退至 %s", exog_col, fallback)
                resolved_exog = fallback
            else:
                logger.warning("  %s: 外生变量 %s 不存在 → 回退 HW", endog_col, exog_col)
                hw_model = train_single_hw(data, endog_col, hw_params.get(endog_col, {}))
                models[endog_col] = hw_model
                model_types[endog_col] = "hw"
                if hw_model is not None:
                    hw_count += 1
                else:
                    failed_count += 1
                continue

        # ── 尝试 SARIMAX ──
        order_info = sub_best_orders.get(endog_col, {})
        order = order_info.get("order")
        seasonal_order = order_info.get("seasonal_order")

        if not order or not seasonal_order:
            logger.warning("  %s: 无有效 order 参数 → 回退 HW", endog_col)
            hw_model = train_single_hw(data, endog_col, hw_params.get(endog_col, {}))
            models[endog_col] = hw_model
            model_types[endog_col] = "hw"
            if hw_model is not None:
                hw_count += 1
            else:
                failed_count += 1
            continue

        exog_cols = [c for c in spring_cols + [resolved_exog] if c in data.columns]
        logger.info("  %s ← %s | order=%s seasonal=%s", endog_col, exog_cols, order, seasonal_order)

        sarimax_model = train_single_sarimax(
            data,
            exog_cols=exog_cols,
            params={"order": order, "seasonal_order": seasonal_order},
            endog_col=endog_col,
        )

        if sarimax_model is not None:
            models[endog_col] = sarimax_model
            model_types[endog_col] = "sarimax"
            sarimax_count += 1
            logger.info("    SARIMAX 成功")
        else:
            # ── SARIMAX 失败 → 回退 HW ──
            logger.info("    SARIMAX 失败 → 回退 HW")
            hw_model = train_single_hw(data, endog_col, hw_params.get(endog_col, {}))
            models[endog_col] = hw_model
            model_types[endog_col] = "hw"
            if hw_model is not None:
                hw_count += 1
            else:
                failed_count += 1

    # ── 汇总日志 ──
    total = len(sub_endog_map)
    logger.info(
        "Hybrid 训练汇总: %d 子项 | SARIMAX: %d | HW: %d | 失败: %d",
        total,
        sarimax_count,
        hw_count,
        failed_count,
    )

    return models, model_types
