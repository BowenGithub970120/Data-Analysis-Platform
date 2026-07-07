"""SARIMAX 模型训练模块"""

import itertools
import logging

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .config import SUB_EXOG_FALLBACK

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
        print(f"   模型训练失败: {e}")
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

    print("\n训练长期预测模型")
    print(f"   训练数据范围：{train_dt.index.min().date()} 至 {train_dt.index.max().date()}（共 {len(train_dt)} 个月）")

    cpi_dates = train_dt["cpi_ring"].dropna().index
    train_end_date = cpi_dates.max() if len(cpi_dates) > 0 else train_dt.index.max()

    model_food = train_single_sarimax(train_dt, food_exog, long_params["food"], True)
    model_nonfood = train_single_sarimax(train_dt, nonfood_exog, long_params["nonfood"], False)

    print("\n长期模型训练完成")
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
        print(f"\n{model_name}系数：")
        print(coef_df.round(4).to_string())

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
    print(f"\n  网格搜索: {endog_col} | {total} 个组合 (p∈{ps} d∈{ds} q∈{qs} P∈{Ps} D∈{Ds} Q∈{Qs} s={s})")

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
        except Exception:
            pass

        if (i + 1) % 24 == 0 or i == total - 1:
            print(f"    进度 {i + 1}/{total} | 成功 {n_success} | 当前最优 BIC={best_bic:.2f}")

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
        print(f"  最优参数: order={best_order} seasonal={best_seasonal} BIC={best_bic:.2f}")
    else:
        print("  网格搜索失败：无有效模型")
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

    models = {}
    print("\n训练食品子项 SARIMAX 模型：")

    for endog_col, exog_col in sub_endog_map.items():
        if endog_col not in data.columns:
            print(f"  跳过 {endog_col}: 数据中不存在")
            models[endog_col] = None
            continue

        # 外生变量列名回退（如 veg28 → veg）
        resolved_exog = exog_col
        if exog_col not in data.columns:
            fallback = SUB_EXOG_FALLBACK.get(exog_col)
            if fallback and fallback in data.columns:
                print(f"  外生变量 {exog_col} 不存在，回退至 {fallback}")
                resolved_exog = fallback
            else:
                print(f"  跳过 {endog_col}: 外生变量 {exog_col} 不存在")
                models[endog_col] = None
                continue

        order_info = sub_orders.get(endog_col, {})
        order = order_info.get("order")
        seasonal_order = order_info.get("seasonal_order")

        if not order or not seasonal_order:
            print(f"  跳过 {endog_col}: 无有效 order 参数")
            models[endog_col] = None
            continue

        exog_cols = [c for c in spring_cols + [resolved_exog] if c in data.columns]
        print(f"  {endog_col} ← {exog_cols} | order={order} seasonal={seasonal_order}")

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
            print("    训练失败")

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

    print("\n训练长期预测模型（方案B：子项外生变量）")
    print(f"   训练数据范围：{train_dt.index.min().date()} 至 {train_dt.index.max().date()}（共 {len(train_dt)} 个月）")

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

    print("\n长期模型训练完成（方案B）")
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

    print("\n生成子项滚动预测（用于方案B外生变量）：")

    for endog_col, exog_col in sub_endog_map.items():
        if endog_col not in data.columns:
            result[endog_col] = np.nan
            continue
        # 外生变量列名回退（如 veg28 → veg）
        resolved_exog = exog_col
        if exog_col not in data.columns:
            fallback = SUB_EXOG_FALLBACK.get(exog_col)
            if fallback and fallback in data.columns:
                print(f"  外生变量 {exog_col} 不存在，回退至 {fallback}")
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
                except Exception:
                    continue

        result[endog_col] = pred_series
        valid_count = pred_series.notna().sum()
        print(f"  {endog_col:20s} | 有效预测 {valid_count}/{len(pred_dates)}")

    return result


def synthesize_food_ring_from_sub_items(
    sub_rolling: pd.DataFrame,
    sub_weights: dict,
    data_index: pd.DatetimeIndex,
) -> pd.Series:
    """从子项滚动预测值加权合成 food_ring（方案A训练目标）。

    对每个时间点 t，用 t 时刻的子项预测值和子项权重加权合成。
    权重按时间对齐并前向填充（年度权重只发布一次）。

    Parameters
    ----------
    sub_rolling : pd.DataFrame
        子项滚动预测值（generate_sub_item_forecasts 返回值），列为 endog_col
    sub_weights : dict
        {endog_col: pd.Series}，子项权重序列，索引为日期
    data_index : pd.DatetimeIndex
        目标 food_ring 的日期索引

    Returns
    -------
    pd.Series
        合成的 food_ring 序列，索引为 data_index
    """
    result = pd.Series(np.nan, index=data_index, name="food_ring_synthesized")

    # 前向填充权重并对齐到 sub_rolling 的索引
    weights_aligned = {}
    for endog_col, ws in sub_weights.items():
        if ws is None or len(ws.dropna()) == 0:
            continue
        if endog_col not in sub_rolling.columns:
            continue
        ws_filled = ws.reindex(data_index).ffill()
        weights_aligned[endog_col] = ws_filled

    if not weights_aligned:
        logger.warning("无有效子项权重，无法合成 food_ring")
        return result

    # 逐日期加权合成
    for date in sub_rolling.index:
        if date not in data_index:
            continue

        w_sum = 0.0
        synthesized = 0.0
        for endog_col, ws in weights_aligned.items():
            w = ws.get(date)
            if w is None or np.isnan(w):
                continue
            pred = sub_rolling.loc[date, endog_col]
            if np.isnan(pred):
                continue
            synthesized += pred * w
            w_sum += w

        if w_sum > 0:
            result.loc[date] = synthesized / w_sum

    valid = result.notna().sum()
    logger.info("子项合成 food_ring: %d/%d 有效值", valid, len(result))
    return result


def train_long_model_food_sub_synthesis(
    data: pd.DataFrame,
    sub_rolling_forecasts: pd.DataFrame,
    sub_weights: dict,
    food_exog: list,
    nonfood_exog: list,
    long_params: dict,
    train_window_months: int | None = None,
    end_date=None,
) -> tuple:
    """方案A：用子项合成的 food_ring 作为 SARIMAX 训练目标。

    核心理念（防泄漏）：
      1. 先用 t-1 之前数据训练子项模型，预测 t 时刻的子项环比
      2. 将子项预测值加权合成为 food_ring（防泄漏的训练目标）
      3. 用合成的 food_ring 作为 SARIMAX 的内生变量训练
      4. 外生变量仍用标准市场变量（veg_l3, pork_l3 等）

    与方案B的区别：
      - 方案A：子项 → 合成 → SARIMAX 训练目标
      - 方案B：子项 → 直接作为 → SARIMAX 外生变量

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    sub_rolling_forecasts : pd.DataFrame
        generate_sub_item_forecasts 的返回值
    sub_weights : dict
        {endog_col: pd.Series} 子项权重序列
    food_exog : list[str]
        食品模型的标准外生变量列名（veg_l3, pork_l3 等）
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
        (model_food, model_nonfood, train_end_date)
    """
    if train_window_months:
        full_end = pd.Timestamp(end_date) if end_date else data.index[-1]
        start_ts = full_end - pd.DateOffset(months=train_window_months)
        train_dt = data.loc[start_ts:full_end]
    else:
        train_dt = data.loc[:end_date]

    print("\n训练长期预测模型（方案A：子项合成训练目标）")
    print(f"   训练数据范围：{train_dt.index.min().date()} 至 {train_dt.index.max().date()}（共 {len(train_dt)} 个月）")

    cpi_dates = train_dt["cpi_ring"].dropna().index
    train_end_date = cpi_dates.max() if len(cpi_dates) > 0 else train_dt.index.max()

    # ── 合成 food_ring ──
    synthesized_food_ring = synthesize_food_ring_from_sub_items(
        sub_rolling_forecasts, sub_weights, train_dt.index
    )

    # 将合成 food_ring 加入训练数据
    train_dt_synthesized = train_dt.copy()
    train_dt_synthesized["food_ring"] = synthesized_food_ring

    # 训练食品模型（目标 = 合成的 food_ring，外生变量 = 标准市场变量）
    model_food = train_single_sarimax(
        train_dt_synthesized, food_exog, long_params["food"], True
    )
    # 非食品模型不变
    model_nonfood = train_single_sarimax(train_dt, nonfood_exog, long_params["nonfood"], False)

    print("\n长期模型训练完成（方案A）")
    extract_coefficients(model_food, "食品CPI模型（子项合成训练目标）")
    extract_coefficients(model_nonfood, "非食品CPI模型")

    return model_food, model_nonfood, train_end_date
