"""
analysis_engine.features — 时间序列特征工程（纯函数）

主要供 Insight 模型使用，封装 lag / rolling / 外生变量 / 日历特征构建。
不含业务逻辑和 IO。
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

# 默认特征配置（与 Insight DEFAULT_RUNTIME_CONFIG 保持一致）
_DEFAULT_FEATURE_LAGS = [1, 2, 3, 6, 12]
_DEFAULT_ROLLING_WINDOWS = [3, 6]


def safe_linear_fit(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """
    OLS 线性拟合（数值安全），返回系数向量 [intercept, coef_1, ...]。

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
    except Exception:
        n_feat = x.shape[1] if x.ndim > 1 else 1
        return np.zeros(1 + n_feat, dtype=float)


def predict_with_coeffs(coeffs: np.ndarray, row: pd.Series, feature_cols: list[str]) -> float:
    """用线性系数向量对单行 feature_cols 做预测（含 intercept）。"""
    vector = np.array([1.0] + [float(row.get(col, 0.0)) for col in feature_cols], dtype=float)
    return float(vector @ coeffs)


def build_feature_design(
    monthly_df: pd.DataFrame,
    target_col: str,
    runtime_config: dict[str, Any],
    default_seasonal_period: int = 12,
) -> tuple[pd.DataFrame, list[str]]:
    """
    构建特征矩阵（适用于 Insight 月度回归模型）。

    Returns:
        (df_with_features, feature_cols) — 含特征的 DataFrame 和特征列名列表。
    """
    df = monthly_df.copy().sort_values("date").reset_index(drop=True)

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

    if feature_include_arrive and "arrive_actual" in df.columns:
        df["arrive_lag_1"] = df["arrive_actual"].shift(1)
        df["arrive_rolling_mean_3"] = df["arrive_actual"].shift(1).rolling(3).mean()
    if feature_include_shipment and "shipment_actual_total" in df.columns:
        df["shipment_lag_1"] = df["shipment_actual_total"].shift(1)
    if "import_yoy" in df.columns:
        df["import_yoy_lag_1"] = df["import_yoy"].shift(1)
    if feature_include_price and "frozen_import_price" in df.columns:
        df["price_lag_1"] = df["frozen_import_price"].shift(1)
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
    return df, feature_cols


def make_next_feature_row(
    design_df: pd.DataFrame,
    target_col: str,
    feature_cols: list[str],
    next_target_seed: float,
) -> pd.Series:
    """
    为迭代预测生成下一步的特征行。

    将最新观测值填入 lag 特征，rolling 均值等用历史数据计算。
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

    return pd.Series(next_row)
