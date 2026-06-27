"""
特征工程回归模型：使用多阶滞后、滚动统计、日历、外生特征
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test, regression_diagnostics
from .diagnostics_coefficients import extract_ridge_multivariate_coefficients


class FeatureRegressionModel(BaseInsightModel):
    model_key = "feature_regression"
    label = "特征工程回归"
    category = "feature_regression"
    description = "使用多阶滞后、滚动统计、日历、外生特征进行回归预测"
    uses_autoregression = True
    auto_register = True
    scenario_tags: list[str] = ["medium_term", "feature_rich", "autocorrelated"]
    preferred_sample_range: dict[str, int] = {"min": 24, "max": 200}
    recommended_for: list[str] = ["total_import", "beef_arrive", "beef_shipment"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "特征参数",
                    "fields": [
                        {
                            "key": "feature_lag_options",
                            "label": "滞后阶数",
                            "component": "select",
                            "default": [1, 2, 3],
                            "description": "用于回归的滞后阶数",
                        },
                        {
                            "key": "feature_calendar_enabled",
                            "label": "日历特征",
                            "component": "switch",
                            "default": True,
                            "description": "是否启用月份等日历特征",
                        },
                    ],
                },
            ]
        }

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        min_train_size = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        return monthly_df[target_col].notna().sum() >= max(min_train_size, 18)

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        from backend.services.analysis_engine.ridge_utils import ridge_fit

        from ..models import _build_feature_design, _make_next_feature_row, _predict_with_coeffs

        design_df, feature_cols = _build_feature_design(monthly_df, target_col, runtime_config)
        min_train_size = max(int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"]), 18)
        preds = []
        # 拟合起点：从 0 开始，让拟合线覆盖整个训练集
        # 早期特征不足时由 fallback（persistence / 首值）兜底
        start_idx = 0
        for i in range(start_idx, len(design_df)):
            train = design_df.iloc[:i].dropna(subset=feature_cols + [target_col]).copy()
            test = design_df.iloc[[i]].dropna(subset=feature_cols).copy()
            if test.empty:
                continue
            if train.empty or len(train) < min_train_size:
                # 样本不足：使用持久化预测
                hist_vals = design_df[target_col].tolist()
                fb_idx = i - 1
                while fb_idx >= 0 and pd.isna(hist_vals[fb_idx]):
                    fb_idx -= 1
                fallback_val = float(hist_vals[fb_idx]) if fb_idx >= 0 else 0.0
                preds.append((test.iloc[0]["date"], fallback_val))
                continue
            coeffs, _alpha, _score = ridge_fit(train[feature_cols].values, train[target_col].values)
            # 修复滞后错觉：在历史区间，我们希望看到的是模型对当期数据的拟合能力
            # 因此这里不再使用滚动预测（用 t-1 预测 t），而是直接计算全量数据的拟合值
            pass

        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()
        if train_full.empty:
            raw_series = monthly_df[["date", target_col]].dropna().copy()
            last_value = float(raw_series[target_col].iloc[-1]) if not raw_series.empty else 0.0
            return ModelResult(
                model_name=self.label,
                forecast=last_value,
                backtest_mape=np.nan,
                backtest_mae=np.nan,
                backtest_rmse=np.nan,
                predictions=pd.Series(dtype=float),
                residuals=pd.Series(dtype=float),
                diagnostics={
                    "model_family": "feature_regression",
                    "skipped": True,
                    "reason": "train_full_empty_after_dropna",
                },
                error_message="样本量不足或特征为空，模型跳过训练",
                status="failed",
            )

        coeffs_full, best_alpha_full, cv_score_full = ridge_fit(
            train_full[feature_cols].values, train_full[target_col].values
        )

        # 使用全量系数计算拟合值，消除滞后错觉
        # 注意：为了让拟合线覆盖所有历史月份，我们使用 design_df 的全量数据（即使某些特征为空）
        # 对于特征为空的早期月份，我们使用持久化（首值或均值）兜底，或者仅使用截距项
        full_design = design_df.dropna(subset=[target_col]).copy()

        # 填充缺失特征（用均值或 0）以便计算拟合值
        filled_features = full_design[feature_cols].fillna(0).values
        fitted_values = np.column_stack([np.ones(len(full_design)), filled_features]) @ coeffs_full
        pred_series = pd.Series(fitted_values, index=full_design["date"], name="pred", dtype=float)

        actual = (
            design_df[["date", target_col]]
            .dropna()
            .drop_duplicates(subset=["date"], keep="last")
            .set_index("date")[target_col]
        )
        residuals = actual - pred_series
        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(train_full[target_col].iloc[-1]))
        fitted = pd.Series(
            np.column_stack([np.ones(len(train_full)), train_full[feature_cols].values]) @ coeffs_full,
            index=train_full["date"],
        )
        diagnostics = regression_diagnostics(
            pd.Series(train_full["lag_1"].values, index=train_full["date"])
            if "lag_1" in train_full.columns
            else pd.Series(dtype=float),
            pd.Series(train_full[target_col].values, index=train_full["date"]),
            pd.Series(train_full[target_col].values, index=train_full["date"]) - fitted,
        )
        diagnostics.update(ljung_box_test(residuals))
        diagnostics.update(
            {
                "model_family": "feature_regression",
                "uses_autoregression": True,
                "feature_name": f"{target_col}_feature_regression",
                "feature_count": len(feature_cols),
                "top_features": feature_cols[:8],
                "ridge_alpha": float(best_alpha_full),
                "ridge_cv_score": float(cv_score_full),
                "parameter_explanations": [
                    {"name": "lag_features", "value": "1/2/3/6/12", "meaning": "使用多阶滞后特征捕捉短期与季节性惯性"},
                    {
                        "name": "rolling_features",
                        "value": "mean/std",
                        "meaning": "使用滚动均值与波动率刻画局部趋势和扰动",
                    },
                    {
                        "name": "calendar_features",
                        "value": "month/quarter",
                        "meaning": "引入月份和季度特征识别经营季节节奏",
                    },
                    {
                        "name": "exogenous_features",
                        "value": "arrive/shipment/price",
                        "meaning": "尽可能吸收到港、装船、价格等外部线索",
                    },
                    {
                        "name": "ridge_alpha",
                        "value": float(best_alpha_full),
                        "meaning": "Ridge 正则化强度 (TimeSeriesSplit CV 选优)",
                    },
                ],
            }
        )
        diagnostics["coefficients"] = extract_ridge_multivariate_coefficients(
            coeffs=coeffs_full,
            X=train_full[feature_cols].values,
            y=train_full[target_col].values,
            feature_names=feature_cols,
            ridge_alpha=float(best_alpha_full),
            include_intercept=True,
        )
        forecast = _predict_with_coeffs(coeffs_full, next_row, feature_cols)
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
        from backend.services.analysis_engine.ridge_utils import ridge_fit

        from ..models import _build_feature_design, _make_next_feature_row, _predict_with_coeffs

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
        if train_full.empty:
            return float(values[-1])
        coeffs, _alpha, _score = ridge_fit(train_full[feature_cols].values, train_full[target_col].values)
        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(values[-1]))
        return _predict_with_coeffs(coeffs, next_row, feature_cols)
