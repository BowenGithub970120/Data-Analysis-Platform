"""
特征工程回归模型：使用多阶滞后、滚动统计、日历、外生特征
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ...domain.constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ...domain.registry import BaseInsightModel
from ...domain.stats import calc_mae, calc_mape, calc_rmse, ljung_box_test, regression_diagnostics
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
        """
        滚动预测回测（消除信息泄漏）。

        逐月 refit：用 [0..t-1] 数据拟合 Ridge，预测 t。
        MAPE 基于滚动预测值计算，与 arimax.py 口径完全一致。
        """
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit

        from ...domain.models import _build_feature_design, _make_next_feature_row, _predict_with_coeffs

        design_df, feature_cols = _build_feature_design(monthly_df, target_col, runtime_config)
        min_train_size = max(int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"]), 18)

        # ── 滚动预测回测（逐月 refit） ─────────────────────────────────
        preds: dict[Any, float] = {}
        for i in range(min_train_size, len(design_df)):
            train = design_df.iloc[:i].dropna(subset=feature_cols + [target_col]).copy()
            test_row = design_df.iloc[[i]].dropna(subset=feature_cols).copy()
            if test_row.empty or train.empty or len(train) < min_train_size:
                hist = design_df[target_col].dropna().tolist()
                preds[design_df.iloc[i]["date"]] = float(hist[-1]) if hist else 0.0
                continue
            coeffs, _, _ = ridge_fit(train[feature_cols].values, train[target_col].values)
            next_row = _make_next_feature_row(train, target_col, feature_cols, float(train[target_col].iloc[-1]))
            preds[test_row.iloc[0]["date"]] = _predict_with_coeffs(coeffs, next_row, feature_cols)

        if not preds:
            raw = monthly_df[["date", target_col]].dropna()
            return ModelResult(
                model_name=self.label,
                forecast=float(raw[target_col].iloc[-1]) if not raw.empty else 0.0,
                backtest_mape=np.nan,
                backtest_mae=np.nan,
                backtest_rmse=np.nan,
                predictions=pd.Series(dtype=float),
                residuals=pd.Series(dtype=float),
                diagnostics={"model_family": "feature_regression", "skipped": True, "reason": "no_rolling_preds"},
                error_message="样本量不足，模型跳过训练",
                status="failed",
            )

        pred_series = pd.Series(preds, name="pred", dtype=float)
        actual = (
            design_df[["date", target_col]]
            .dropna()
            .drop_duplicates(subset=["date"], keep="last")
            .set_index("date")[target_col]
        )
        common_idx = pred_series.index.intersection(actual.index)
        residuals = actual.loc[common_idx] - pred_series.loc[common_idx]

        # ── 全量拟合（用于诊断系数和 forecast_step） ───────────────────
        train_full = design_df.dropna(subset=feature_cols + [target_col]).copy()
        if train_full.empty:
            return ModelResult(
                model_name=self.label,
                forecast=float(monthly_df[target_col].dropna().iloc[-1]),
                backtest_mape=calc_mape(actual.loc[common_idx], pred_series.loc[common_idx]),
                backtest_mae=calc_mae(actual.loc[common_idx], pred_series.loc[common_idx]),
                backtest_rmse=calc_rmse(actual.loc[common_idx], pred_series.loc[common_idx]),
                predictions=pred_series,
                residuals=residuals,
                diagnostics={"model_family": "feature_regression", "skipped": True, "reason": "train_full_empty"},
                error_message="全量拟合数据不足",
                status="failed",
            )

        coeffs_full, best_alpha_full, cv_score_full = ridge_fit(
            train_full[feature_cols].values, train_full[target_col].values
        )
        next_row = _make_next_feature_row(train_full, target_col, feature_cols, float(train_full[target_col].iloc[-1]))
        forecast = _predict_with_coeffs(coeffs_full, next_row, feature_cols)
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
                "backtest_method": "rolling",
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
        return ModelResult(
            self.label,
            forecast,
            calc_mape(actual.loc[common_idx], pred_series.loc[common_idx]),
            calc_mae(actual.loc[common_idx], pred_series.loc[common_idx]),
            calc_rmse(actual.loc[common_idx], pred_series.loc[common_idx]),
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
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit

        from ...domain.models import _build_feature_design, _make_next_feature_row, _predict_with_coeffs

        target_col = runtime_config.get("target_col", "total_import")
        horizon_df = pd.DataFrame(
            {
                "date": pd.date_range(
                    end=monthly_df["date"].dropna().iloc[-1] + pd.offsets.MonthEnd(1),
                    periods=len(values),
                    freq="ME",  # pandas>=2.2 月末频率别名（3.0 起 "M" 已移除）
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

    def train_once(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> Any:
        """B 类：仅用真实历史值训练一次 Ridge，返回 (coeffs, feature_cols, target_col)。"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit

        from ...domain.models import _build_feature_design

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

        coeffs, _alpha, _score = ridge_fit(train_full[feature_cols].values, train_full[target_col].values)
        return (coeffs, feature_cols, target_col)

    def predict_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        trained: Any,
    ) -> float:
        """B 类：基于已训练 Ridge 系数预测一步（不 retrain）。"""
        from ...domain.models import _build_feature_design, _make_next_feature_row, _predict_with_coeffs

        if trained is None:
            return self.forecast_step(values, model_result, runtime_config, monthly_df)

        coeffs, feature_cols, target_col = trained

        horizon_df = pd.DataFrame(
            {
                "date": pd.date_range(
                    end=monthly_df["date"].dropna().iloc[-1] + pd.offsets.MonthEnd(1),
                    periods=len(values),
                    freq="ME",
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
