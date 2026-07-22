"""
analysis_engine.features — 时间序列特征工程（纯函数）

主要供 Insight 模型使用，封装 lag / rolling / 外生变量 / 日历特征构建。
不含业务逻辑和 IO。
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

import logging
logger = logging.getLogger(__name__)

# 默认特征配置（与 Insight DEFAULT_RUNTIME_CONFIG 保持一致）
_DEFAULT_FEATURE_LAGS = [1, 2, 3, 6, 12]
_DEFAULT_ROLLING_WINDOWS = [3, 6]


def safe_linear_fit(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """
    OLS 线性拟合（数值安全），返回系数向量 [intercept, coef_1, ...].

    与 Ridge 版 ridge_fit 分开维护：
    - 本函数保持 OLS（无正则化），供通用特征工程使用
    - Ridge 回归请直接调用 ridge_fit()（insight_models 中的 4 个 OLS 模型已直接使用）
    """
    n_samples, n_features = x.shape if x.ndim > 1 else (len(x), 1)
    if n_samples < 2 or (hasattr(x, "shape") and x.ndim > 1 and n_features == 0):
        n_feat = 1 if x.ndim == 1 else (x.shape[1] if x.ndim > 1 else 1)
        return np.zeros(1 + (x.shape[1] if x.ndim > 1 else 1), dtype=float)

    try:
        from numpy.linalg import lstsq

        x_aug = np.column_stack([np.ones(n_samples, dtype=float), x])
        coef, _residuals, rank, _s = lstsq(x_aug, y, rcond=None)
        if rank < x_aug.shape[1]:
            # 秩亏：回退到最小二乘伪逆
            coef = np.linalg.pinv(x_aug) @ y
        return coef
    except Exception as e:
        logger.exception("Unexpected error in features")

        n_feat = x.shape[1] if x.ndim > 1 else 1
        return np.zeros(1 + n_feat, dtype=float)


def predict_with_coeffs(coeffs: np.ndarray, row: pd.Series, feature_cols: list[str]) -> float:
    """用线性系数向量对单行 feature_cols 做预测（含 intercept）。"""
    vector = np.array([1.0] + [float(row.get(col, 0.0)) for col in feature_cols], dtype=float)
    return float(vector @ coeffs)


# ── 外生变量平稳性 ─────────────────────────────────────────────────────────

# 原始外生变量列名 → 翻译后 lag 列名前缀
_EXOG_RAW_COLS = {
    "arrive_actual": "arrive",
    "frozen_import_price": "price",
    "shipment_actual_total": "shipment",
    "import_yoy": "import_yoy",
}


def _adf_test(series: pd.Series) -> tuple[float, float]:
    """
    执行 ADF 平稳性检验。

    Returns:
        (statistic, p_value)

    数据不足 12 期时返回 (0.0, 1.0)，表示无法拒绝非平稳假设。
    """
    import warnings

    clean = series.dropna()
    if len(clean) < 12:
        return (0.0, 1.0)  # 数据太少，不折腾，直接认为非平稳
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from statsmodels.tsa.stattools import adfuller

            result = adfuller(clean, maxlag=min(4, len(clean) // 4), autolag="AIC")
            return (float(result[0]), float(result[1]))  # statistic, p_value
    except Exception as e:
        logger.exception("Unexpected error in features")

        return (0.0, 1.0)


def _ensure_exog_stationarity(
    df: pd.DataFrame,
    runtime_config: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    对原始外生变量列做 ADF 检验，非平稳则一阶差分。

    差分列命名规则：{raw_col}_diff（保留原始列不变，供 lag/rolling 等下游派生特征使用）。

    Returns:
        (transformed_df, transforms) — transforms 形如 {raw_col: {"method": "diff1", "last_value": ...}}
        当没有任何列需要差分时，transforms 为空 dict。
    """
    transforms: dict[str, Any] = {}
    df = df.copy()

    for raw_col in _EXOG_RAW_COLS:
        if raw_col not in df.columns:
            continue
        # 只对数值列检验
        if not pd.api.types.is_numeric_dtype(df[raw_col]):
            continue

        raw_series = df[raw_col].dropna()
        if len(raw_series) < 12:
            continue  # 数据太少，跳过 ADF

        _stat, p_value = _adf_test(raw_series)
        # p_value > 0.05 → 无法拒绝"非平稳"原假设 → 需要差分
        if p_value > 0.05:
            diff_col = f"{raw_col}_diff"
            # 一阶差分：x_diff[t] = x[t] - x[t-1]
            df[diff_col] = df[raw_col].diff()
            # 记录变换信息（含最后一期原始值，供 make_next_feature_row 反变换用）
            transforms[raw_col] = {
                "method": "diff1",
                "diff_col": diff_col,
                "last_value": float(raw_series.iloc[-1]) if len(raw_series) > 0 else 0.0,
            }

    if transforms:
        runtime_config["feature_transforms"] = transforms
    return df, runtime_config


# ── 特征筛选（Batch 2） ───────────────────────────────────────────────────


def _select_features_vif(
    df: pd.DataFrame,
    feature_cols: list[str],
    threshold: float = 10.0,
) -> list[str]:
    """
    基于方差膨胀因子（VIF）递归剔除高度共线性特征。

    VIF > threshold 的特征被逐个剔除（每次移除 VIF 最高的列），
    直到所有剩余特征的 VIF <= threshold 或只剩 1 个特征。

    保留策略：时间结构特征（lag_*, rolling_*, mom_*, yoy_*）优先于外生变量 lag。
    """
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    if len(feature_cols) <= 1:
        return feature_cols

    # 准备特征矩阵（去掉 NaN 行，VIF 需要完整数据）
    X = df[feature_cols].dropna()
    if len(X) < len(feature_cols) + 1:
        return feature_cols  # 数据太少，跳过

    remaining = list(feature_cols)
    max_iter = len(feature_cols)

    for _ in range(max_iter):
        if len(remaining) <= 1:
            break
        X_sub = X[remaining]
        try:
            vif_values = [variance_inflation_factor(X_sub.values, i) for i in range(X_sub.shape[1])]
        except Exception as e:
            logger.exception("Unexpected error in features")

            break  # 数值问题，停止筛选

        max_vif = max(vif_values)
        if max_vif <= threshold:
            break

        # 移除 VIF 最高的特征
        max_idx = vif_values.index(max_vif)
        remaining.pop(max_idx)
        # 静默移除，避免日志噪声

    return remaining


def _select_features_lasso(
    df: pd.DataFrame,
    feature_cols: list[str],
    target_col: str,
) -> list[str]:
    """
    基于 LassoCV 的特征筛选：系数为 0 的特征被剔除。

    使用 5 折 CV 选 alpha，适合中小样本。
    """
    from sklearn.linear_model import LassoCV

    if len(feature_cols) <= 1:
        return feature_cols

    X = df[feature_cols].dropna()
    y = df.loc[X.index, target_col].dropna()

    # 对齐索引
    common_idx = X.index.intersection(y.index)
    X = X.loc[common_idx]
    y = y.loc[common_idx]

    if len(X) < len(feature_cols) + 5:
        return feature_cols  # 数据太少，跳过

    try:
        lasso = LassoCV(cv=min(5, len(X) // 3), random_state=42, max_iter=5000)
        lasso.fit(X.values, y.values)
        nonzero_mask = np.abs(lasso.coef_) > 1e-8
        selected = [col for col, keep in zip(feature_cols, nonzero_mask, strict=False) if keep]
        return selected if len(selected) >= 1 else feature_cols
    except Exception as e:
        logger.exception("Unexpected error in features")

        return feature_cols  # Lasso 失败时回退到原始特征集


def build_feature_design(
    monthly_df: pd.DataFrame,
    target_col: str,
    runtime_config: dict[str, Any],
    default_seasonal_period: int = 12,
) -> tuple[pd.DataFrame, list[str]]:
    """
    构建特征矩阵（适用于 Insight 月度回归模型）。

    ADF 平稳性处理：
    - 对 arrive_actual / frozen_import_price / shipment_actual_total / import_yoy 做 ADF 检验
    - 非平稳列自动一阶差分，差分列命名为 {raw_col}_diff，原始列保留
    - 变换信息写入 runtime_config["feature_transforms"]，供 make_next_feature_row 使用

    Returns:
        (df_with_features, feature_cols) — 含特征的 DataFrame 和特征列名列表。
    """
    df = monthly_df.copy().sort_values("date").reset_index(drop=True)

    # ── Batch 1: 外生变量平稳性处理 ────────────────────────────────────────
    df, runtime_config = _ensure_exog_stationarity(df, runtime_config)

    seasonal_period = int(runtime_config.get("seasonal_period") or default_seasonal_period)
    selected_feature_lags = [
        int(item) for item in (runtime_config.get("selected_feature_lags") or _DEFAULT_FEATURE_LAGS)
    ]
    selected_feature_lags = sorted({lag for lag in selected_feature_lags if lag > 0}) or _DEFAULT_FEATURE_LAGS
    feature_rolling_windows = [
        int(item) for item in (runtime_config.get("feature_rolling_windows") or _DEFAULT_ROLLING_WINDOWS)
    ]
    feature_rolling_windows = sorted({w for w in feature_rolling_windows if w >= 2}) or _DEFAULT_ROLLING_WINDOWS
    feature_calendar_enabled = bool(runtime_config.get("feature_calendar_enabled", True))
    feature_include_arrive = bool(runtime_config.get("feature_include_arrive", True))
    feature_include_shipment = bool(runtime_config.get("feature_include_shipment", True))
    feature_include_price = bool(runtime_config.get("feature_include_price", True))

    df["time_index"] = np.arange(len(df), dtype=float)
    df["month_num"] = df["date"].dt.month.astype(int)
    df["quarter_num"] = df["date"].dt.quarter.astype(int)

    for lag in selected_feature_lags:
        df[f"lag_{lag}"] = df[target_col].shift(lag)
    if 1 in selected_feature_lags and 2 in selected_feature_lags:
        df["mom_change_1"] = df["lag_1"] - df["lag_2"]
    if 1 in selected_feature_lags and seasonal_period in selected_feature_lags:
        df["yoy_change_12"] = df["lag_1"] - df[f"lag_{seasonal_period}"]
    for window in feature_rolling_windows:
        df[f"rolling_mean_{window}"] = df[target_col].shift(1).rolling(window).mean()
        df[f"rolling_std_{window}"] = df[target_col].shift(1).rolling(window).std(ddof=0)

    # ── 外生变量特征（含差分列） ─────────────────────────────────────────
    runtime_config.get("feature_transforms", {})

    if feature_include_arrive and "arrive_actual" in df.columns:
        df["arrive_lag_1"] = df["arrive_actual"].shift(1)
        df["arrive_rolling_mean_3"] = df["arrive_actual"].shift(1).rolling(3).mean()
        # 差分列也有 lag_1，供回归模型选择使用
        if "arrive_actual_diff" in df.columns:
            df["arrive_diff_lag_1"] = df["arrive_actual_diff"].shift(1)

    if feature_include_shipment and "shipment_actual_total" in df.columns:
        df["shipment_lag_1"] = df["shipment_actual_total"].shift(1)
        if "shipment_actual_total_diff" in df.columns:
            df["shipment_diff_lag_1"] = df["shipment_actual_total_diff"].shift(1)

    if "import_yoy" in df.columns:
        df["import_yoy_lag_1"] = df["import_yoy"].shift(1)
        if "import_yoy_diff" in df.columns:
            df["import_yoy_diff_lag_1"] = df["import_yoy_diff"].shift(1)

    if feature_include_price and "frozen_import_price" in df.columns:
        df["price_lag_1"] = df["frozen_import_price"].shift(1)
        if "frozen_import_price_diff" in df.columns:
            df["price_diff_lag_1"] = df["frozen_import_price_diff"].shift(1)

    if feature_include_shipment and "shipment_gap" in df.columns:
        df["shipment_gap_lag_1"] = df["shipment_gap"].shift(1)
    if feature_include_arrive and "arrive_gap" in df.columns:
        df["arrive_gap_lag_1"] = df["arrive_gap"].shift(1)

    if feature_calendar_enabled:
        month_dummies = pd.get_dummies(df["month_num"], prefix="month", drop_first=True, dtype=float)
        quarter_dummies = pd.get_dummies(df["quarter_num"], prefix="quarter", drop_first=True, dtype=float)
        df = pd.concat([df, month_dummies, quarter_dummies], axis=1)

    exclude_cols = {
        "date",
        "year_month",
        "month_num",
        "quarter_num",
        target_col,
        "country_sum",
        "other_countries",
    }
    feature_cols = [col for col in df.columns if col not in exclude_cols and pd.api.types.is_numeric_dtype(df[col])]

    # ── Batch 2: 特征筛选（VIF / Lasso） ─────────────────────────────────
    selection_method = runtime_config.get("feature_selection_method", "vif")
    if selection_method == "vif" and len(feature_cols) > 1:
        feature_cols = _select_features_vif(df, feature_cols)
    elif selection_method == "lasso" and len(feature_cols) > 1:
        feature_cols = _select_features_lasso(df, feature_cols, target_col)

    return df, feature_cols


def make_next_feature_row(
    design_df: pd.DataFrame,
    target_col: str,
    feature_cols: list[str],
    next_target_seed: float,
) -> pd.Series:
    """
    为迭代预测生成下一步的特征行。

    差分外生变量（如 arrive_actual_diff, price_diff_lag_1 等）作为独立特征列直接使用，
    不需要反变换——回归模型学习的是差分值与目标变量之间的关系。
    """

    next_row: dict[str, Any] = {col: 0.0 for col in design_df.columns if col != "date"}
    next_date = (pd.to_datetime(design_df["date"].iloc[-1]) + pd.offsets.MonthEnd(1)).normalize()
    next_row["date"] = next_date
    next_row[target_col] = np.nan
    next_row["time_index"] = (
        float(design_df["time_index"].iloc[-1] + 1) if "time_index" in design_df.columns else float(len(design_df))
    )
    next_row["month_num"] = int(next_date.month)
    next_row["quarter_num"] = int(next_date.quarter)

    next_row["lag_1"] = float(design_df[target_col].iloc[-1]) if target_col in design_df.columns else next_target_seed
    next_row["lag_2"] = (
        float(design_df[target_col].iloc[-2])
        if len(design_df) >= 2 and target_col in design_df.columns
        else next_row["lag_1"]
    )
    next_row["lag_3"] = (
        float(design_df[target_col].iloc[-3])
        if len(design_df) >= 3 and target_col in design_df.columns
        else next_row["lag_2"]
    )
    next_row["lag_6"] = (
        float(design_df[target_col].iloc[-6])
        if len(design_df) >= 6 and target_col in design_df.columns
        else next_row["lag_3"]
    )
    next_row["lag_12"] = (
        float(design_df[target_col].iloc[-12])
        if len(design_df) >= 12 and target_col in design_df.columns
        else next_row["lag_6"]
    )

    recent_history = design_df[target_col].dropna().astype(float)
    next_row["rolling_mean_3"] = float(recent_history.tail(3).mean()) if len(recent_history) else next_row["lag_1"]
    next_row["rolling_mean_6"] = float(recent_history.tail(6).mean()) if len(recent_history) else next_row["lag_1"]
    next_row["rolling_std_6"] = float(recent_history.tail(6).std(ddof=0)) if len(recent_history) >= 2 else 0.0
    next_row["mom_change_1"] = float(next_row["lag_1"] - next_row["lag_2"])
    next_row["yoy_change_12"] = float(next_row["lag_1"] - next_row["lag_12"])

    for column in design_df.columns:
        if column.startswith("lag_") and column not in next_row:
            lag_value = int(column.split("_")[1])
            next_row[column] = (
                float(design_df[target_col].iloc[-lag_value]) if len(design_df) >= lag_value else next_row["lag_1"]
            )
        if column.startswith("rolling_mean_") and column not in next_row:
            window = int(column.split("_")[-1])
            next_row[column] = float(recent_history.tail(window).mean()) if len(recent_history) else next_row["lag_1"]
        if column.startswith("rolling_std_") and column not in next_row:
            window = int(column.split("_")[-1])
            next_row[column] = float(recent_history.tail(window).std(ddof=0)) if len(recent_history) >= 2 else 0.0

    for col in feature_cols:
        if col.startswith("month_"):
            next_row[col] = 1.0 if col == f"month_{next_date.month}" else 0.0
        elif col.startswith("quarter_"):
            next_row[col] = 1.0 if col == f"quarter_{next_date.quarter}" else 0.0
        elif col in design_df.columns and pd.api.types.is_numeric_dtype(design_df[col]):
            series = design_df[col].dropna().astype(float)
            if col not in next_row:
                next_row[col] = float(series.iloc[-1]) if len(series) else 0.0

    # ── 差分外生变量的特征补全 ───────────────────────────────────────────
    # 差分 lag 列（如 arrive_diff_lag_1）取 design_df 中最后一个非 NaN 值
    for col in design_df.columns:
        if col.endswith("_diff_lag_1") and col not in next_row:
            series = design_df[col].dropna()
            next_row[col] = float(series.iloc[-1]) if len(series) else 0.0

    return pd.Series(next_row)
