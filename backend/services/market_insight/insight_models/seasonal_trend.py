"""
季节趋势回归模型：显式建模时间趋势 + 月份哑变量 + 季节性滞后
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test, regression_diagnostics
from .diagnostics_coefficients import extract_lstsq_coefficients


class SeasonalTrendModel(BaseInsightModel):
    model_key = "seasonal_trend"
    label = "季节趋势回归"
    category = "seasonal_regression"
    description = "显式建模时间趋势 + 月份哑变量 + 季节性滞后"
    uses_autoregression = True
    auto_register = True
    scenario_tags: list[str] = ["seasonal", "trending", "medium_term"]
    preferred_sample_range: dict[str, int] = {"min": 36, "max": 200}
    recommended_for: list[str] = ["total_import", "beef_arrive", "beef_shipment"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "季节参数",
                    "fields": [
                        {
                            "key": "seasonal_period",
                            "label": "季节周期",
                            "component": "input-number",
                            "default": 12,
                            "min": 2,
                            "max": 24,
                            "description": "季节性周期长度（月），通常为12",
                        },
                    ],
                },
                {
                    "name": "趋势参数",
                    "fields": [
                        {
                            "key": "trend_window",
                            "label": "趋势窗口",
                            "component": "input-number",
                            "default": 6,
                            "min": 3,
                            "max": 24,
                            "description": "趋势平滑的移动平均窗口",
                        },
                    ],
                },
            ]
        }

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        df = monthly_df[["date", target_col]].dropna().copy().reset_index(drop=True)
        seasonal_period = int(runtime_config.get("seasonal_period") or DEFAULT_RUNTIME_CONFIG["seasonal_period"])
        min_train_size = max(
            int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"]), seasonal_period
        )

        def _build_design(source_df: pd.DataFrame) -> pd.DataFrame:
            design = source_df[["date", target_col]].copy()
            design["time_index"] = np.arange(len(design), dtype=float)
            design["month_num"] = design["date"].dt.month.astype(int)
            design["lag_1"] = design[target_col].shift(1)
            design["lag_12"] = design[target_col].shift(seasonal_period)
            month_dummies = pd.get_dummies(design["month_num"], prefix="month", drop_first=True, dtype=float)
            return pd.concat([design, month_dummies], axis=1)

        full_design = _build_design(df)
        feature_cols = [col for col in full_design.columns if col not in {"date", target_col, "month_num"}]
        preds = []
        # 拟合起点：从 0 开始，让拟合线覆盖整个训练集
        # 早期 lag_12 为 NaN 时由 fallback 兜底
        start_idx = 0
        for i in range(start_idx, len(full_design)):
            train = full_design.iloc[:i].dropna(subset=feature_cols + [target_col]).copy()
            test = full_design.iloc[[i]].dropna(subset=feature_cols).copy()
            if test.empty:
                continue
            if train.empty or len(train) < min_train_size:
                # 样本不足：使用持久化预测
                hist_vals = df[target_col].tolist()
                fb_idx = i - 1
                while fb_idx >= 0 and pd.isna(hist_vals[fb_idx]):
                    fb_idx -= 1
                fallback_val = float(hist_vals[fb_idx]) if fb_idx >= 0 else 0.0
                preds.append((test.iloc[0]["date"], fallback_val))
                continue
            x = train[feature_cols].astype(float).values
            y = train[target_col].astype(float).values
            x_aug = np.column_stack([np.ones(len(x)), x])
            coeffs, *_ = np.linalg.lstsq(x_aug, y, rcond=None)
            test_x = np.column_stack([np.ones(len(test)), test[feature_cols].astype(float).values])
            preds.append((test.iloc[0]["date"], float(test_x @ coeffs)))
        pred_series = pd.Series({d: v for d, v in preds}, name="pred")
        actual = df.set_index("date")[target_col]
        residuals = actual - pred_series
        train_full = full_design.dropna(subset=feature_cols + [target_col]).copy()
        x = train_full[feature_cols].astype(float).values
        y = train_full[target_col].astype(float).values
        x_aug = np.column_stack([np.ones(len(x)), x])
        coeffs, *_ = np.linalg.lstsq(x_aug, y, rcond=None)
        next_date = (df["date"].iloc[-1] + pd.offsets.MonthEnd(1)).normalize()
        next_feature = {
            "date": next_date,
            target_col: np.nan,
            "time_index": float(len(df)),
            "month_num": int(next_date.month),
            "lag_1": float(df[target_col].iloc[-1]),
            "lag_12": float(df[target_col].iloc[-seasonal_period])
            if len(df) >= seasonal_period
            else float(df[target_col].iloc[-1]),
        }
        for col in feature_cols:
            if col.startswith("month_"):
                next_feature[col] = 1.0 if col == f"month_{next_date.month}" else 0.0
        next_vector = np.array([1.0] + [float(next_feature.get(col, 0.0)) for col in feature_cols], dtype=float)
        fitted = pd.Series(x_aug @ coeffs, index=train_full["date"])
        diagnostics = regression_diagnostics(
            pd.Series(train_full["lag_1"].values, index=train_full["date"]),
            pd.Series(train_full[target_col].values, index=train_full["date"]),
            pd.Series(train_full[target_col].values, index=train_full["date"]) - fitted,
        )
        diagnostics.update(ljung_box_test(residuals))
        diagnostics.update(
            {
                "seasonal_period": seasonal_period,
                "feature_name": f"{target_col}_seasonal_trend",
                "model_family": "seasonal_regression",
                "uses_autoregression": True,
                "parameter_explanations": [
                    {"name": "time_index", "value": "trend", "meaning": "显式建模时间趋势，捕捉长期上行或下行路径"},
                    {"name": "lag_1", "value": 1, "meaning": "引入最近一期水平，保留短期惯性"},
                    {"name": "lag_12", "value": seasonal_period, "meaning": "引入同季节历史值，增强月度季节性识别"},
                    {"name": "month_dummies", "value": 11, "meaning": "使用月份哑变量拟合不同月份固定季节差异"},
                ],
            }
        )
        diagnostics["coefficients"] = extract_lstsq_coefficients(
            coeffs=coeffs,
            feature_names=feature_cols,
            X=x,
            y=y,
            include_intercept=True,
        )
        forecast = float(next_vector @ coeffs)
        return ModelResult(
            self.label,
            forecast,
            calc_mape(actual, pred_series),
            calc_mae(actual, pred_series),
            calc_rmse(actual, pred_series),
            pred_series,
            residuals,
            diagnostics,
        )

    def forecast_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> float:
        # 季节趋势回归需要重建设计矩阵，委托给 _feature_forecast_step
        from ..models import _build_feature_design, _make_next_feature_row, _predict_with_coeffs, _safe_linear_fit

        target_col = runtime_config.get("target_col", "total_import")
        horizon_df = pd.DataFrame(
            {
                "date": pd.date_range(
                    end=monthly_df["date"].dropna().iloc[-1] + pd.offsets.MonthEnd(1),
                    periods=len(values),
                    freq="M",  # pandas 1.x 兼容；2.x 会自动映射 ME
                ),
                target_col: values,
            }
        )
        design_df, feature_cols = _build_feature_design(horizon_df, target_col, runtime_config)
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()
        coeffs = _safe_linear_fit(train_full[feature_cols].values, train_full[target_col].values)
        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(values[-1]))
        return _predict_with_coeffs(coeffs, next_row, feature_cols)

    def train_once(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> Any:
        """B 类：仅用真实历史值训练一次 OLS，返回 (coeffs, feature_cols, target_col)。"""
        from ..models import _build_feature_design, _safe_linear_fit

        target_col = runtime_config.get("target_col", "total_import")

        temp_df = pd.DataFrame(
            {
                "date": monthly_df["date"].dropna().iloc[: len(original_values)].reset_index(drop=True),
                target_col: original_values,
            }
        )
        design_df, feature_cols = _build_feature_design(temp_df, target_col, runtime_config)
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()

        if train_full.empty:
            return None

        coeffs = _safe_linear_fit(train_full[feature_cols].values, train_full[target_col].values)
        return (coeffs, feature_cols, target_col)

    def predict_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        trained: Any,
    ) -> float:
        """B 类：基于已训练 OLS 系数预测一步（不 retrain）。"""
        from ..models import _build_feature_design, _make_next_feature_row, _predict_with_coeffs

        if trained is None:
            return self.forecast_step(values, model_result, runtime_config, monthly_df)

        coeffs, feature_cols, target_col = trained

        horizon_df = pd.DataFrame(
            {
                "date": pd.date_range(
                    end=monthly_df["date"].dropna().iloc[-1] + pd.offsets.MonthEnd(1),
                    periods=len(values),
                    freq="M",
                ),
                target_col: values,
            }
        )
        design_df, _ = _build_feature_design(horizon_df, target_col, runtime_config)
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()

        if train_full.empty:
            return float(values[-1])

        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(values[-1]))
        return _predict_with_coeffs(coeffs, next_row, feature_cols)
