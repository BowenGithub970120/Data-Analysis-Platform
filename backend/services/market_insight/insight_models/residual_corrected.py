"""
残差修正回归模型：在特征工程回归基础上继续修正系统性偏差
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from backend.services.analysis_engine.ridge_utils import ridge_fit

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import append_residual_correction


class ResidualCorrectedModel(BaseInsightModel):
    model_key = "residual_corrected_regression"
    label = "残差修正回归"
    category = "residual_regression"
    description = "在特征工程回归基础上继续修正系统性偏差"
    uses_autoregression = True
    auto_register = True
    scenario_tags: list[str] = ["bias_correction", "medium_term", "feature_rich"]
    preferred_sample_range: dict[str, int] = {"min": 30, "max": 200}
    recommended_for: list[str] = ["total_import", "beef_arrive"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "残差修正参数",
                    "fields": [
                        {
                            "key": "residual_correction_enabled",
                            "label": "启用残差修正",
                            "component": "switch",
                            "default": True,
                            "description": "是否启用残差系统性偏差修正",
                        },
                    ],
                },
            ]
        }

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        min_train_size = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        return monthly_df[target_col].notna().sum() >= max(min_train_size, 18) and bool(
            runtime_config.get("residual_correction_enabled", True)
        )

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        from .feature_regression import FeatureRegressionModel

        # 基模型 feature_regression 把 start_idx 设为 0，所以残差修正也覆盖整个训练集区间
        # （不再依赖 backtest_horizon，区间由 history_window 控制）
        base_model = FeatureRegressionModel().backtest(monthly_df, target_col, runtime_config)
        actual = monthly_df[["date", target_col]].dropna().set_index("date")[target_col]
        aligned_predictions = base_model.predictions.reindex(actual.index)
        residual_series = (actual - aligned_predictions).dropna()
        if len(residual_series) < 8:
            diagnostics = dict(base_model.diagnostics)
            diagnostics.update(
                {
                    "model_family": "residual_regression",
                    "residual_correction_applied": False,
                    "parameter_explanations": [
                        *base_model.diagnostics.get("parameter_explanations", []),
                        {
                            "name": "residual_correction",
                            "value": "fallback",
                            "meaning": "残差样本不足，当前退回基础特征工程回归",
                        },
                    ],
                }
            )
            return ModelResult(
                model_name=self.label,
                forecast=base_model.forecast,
                backtest_mape=base_model.backtest_mape,
                backtest_mae=base_model.backtest_mae,
                backtest_rmse=base_model.backtest_rmse,
                predictions=base_model.predictions,
                residuals=base_model.residuals,
                diagnostics=diagnostics,
                error_message=getattr(base_model, "error_message", None),
                status=getattr(base_model, "status", "success"),
            )
        residual_lag = residual_series.shift(1).dropna()
        residual_target = residual_series.reindex(residual_lag.index)
        resid_coeffs, resid_alpha_ridge, resid_cv_score = ridge_fit(
            residual_lag.values.reshape(-1, 1), residual_target.values
        )
        alpha = float(resid_coeffs[0])
        beta = float(resid_coeffs[1]) if len(resid_coeffs) > 1 else 0.0
        # ── Batch 7: 偏差感知残差修正（连续 N 期检测 + 指数平滑）──
        from .bias_correction import apply_bias_aware_correction

        corrected_predictions, bias_info = apply_bias_aware_correction(
            aligned_predictions=aligned_predictions,
            actual=actual,
            residual_series=residual_series,
            alpha=alpha,
            beta=beta,
            min_streak=3,
            smoothing_factor=0.3,
        )
        corrected_residual_series = actual - corrected_predictions
        next_residual_seed = float(residual_series.iloc[-1])
        # ── Batch 7: forecast 也应用 bias_correction 的指数平滑 ──
        base_forecast_correction = float(alpha + beta * next_residual_seed)
        if bias_info.get("bias_streak_detected"):
            from .bias_correction import exponential_smooth_correction

            forecast = float(
                base_model.forecast
                + exponential_smooth_correction(
                    base_correction=base_forecast_correction,
                    streak_residuals=bias_info.get("streak_residuals", []) or [next_residual_seed],
                    smoothing_factor=float(bias_info.get("smoothing_factor", 0.3)),
                )
            )
        else:
            forecast = float(base_model.forecast + base_forecast_correction)
        diagnostics = dict(base_model.diagnostics)
        diagnostics.update(ljung_box_test(corrected_residual_series))
        diagnostics.update(
            {
                "model_family": "residual_regression",
                "uses_autoregression": True,
                "residual_correction_applied": True,
                "residual_alpha": float(alpha),
                "residual_beta": float(beta),
                "residual_ridge_alpha": float(resid_alpha_ridge),
                "residual_ridge_cv_score": float(resid_cv_score),
                "bias_streak_detected": bias_info.get("bias_streak_detected", False),
                "bias_streak_length": bias_info.get("streak_length", 0),
                "bias_streak_direction": bias_info.get("streak_direction"),
                "bias_smoothing_factor": bias_info.get("smoothing_factor"),
                "parameter_explanations": [
                    *base_model.diagnostics.get("parameter_explanations", []),
                    {
                        "name": "residual_alpha",
                        "value": float(alpha),
                        "meaning": "对基础模型残差做一次线性修正的截距项",
                    },
                    {"name": "residual_beta", "value": float(beta), "meaning": "上一期残差对下一期修正幅度的影响系数"},
                ],
            }
        )
        # 在 base 系数后追加残差修正项（含闭式标准误）
        base_coefs = base_model.diagnostics.get("coefficients", [])
        diagnostics["coefficients"] = append_residual_correction(
            base_coefficients=base_coefs,
            residual_intercept=alpha,
            residual_slope=beta,
            residual_X=residual_lag.values.reshape(-1, 1),
            residual_y=residual_target.values,
            residual_ridge_alpha=float(resid_alpha_ridge),
        )
        return ModelResult(
            self.label,
            forecast,
            calc_mape(actual, corrected_predictions),
            calc_mae(actual, corrected_predictions),
            calc_rmse(actual, corrected_predictions),
            corrected_predictions,
            corrected_residual_series,
            diagnostics,
        )

    def forecast_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> float:
        from .feature_regression import FeatureRegressionModel

        # 先用特征工程回归算出基础预测
        base_forecast = FeatureRegressionModel().forecast_step(values, model_result, runtime_config, monthly_df)
        # 叠加残差修正
        if model_result.diagnostics.get("residual_correction_applied"):
            residual_alpha = float(model_result.diagnostics.get("residual_alpha", 0.0))
            residual_beta = float(model_result.diagnostics.get("residual_beta", 0.0))
            last_residual = (
                float(model_result.residuals.dropna().iloc[-1]) if len(model_result.residuals.dropna()) else 0.0
            )
            base_correction = residual_alpha + residual_beta * last_residual

            # Batch 7: 如果 backtest 检测到 bias streak，forecast 也用指数平滑
            if model_result.diagnostics.get("bias_streak_detected"):
                from .bias_correction import exponential_smooth_correction

                # 用残差序列末尾的值构造 streak_residuals
                residual_tail = (
                    model_result.residuals.dropna().tail(model_result.diagnostics.get("bias_streak_length", 3)).tolist()
                )
                return base_forecast + exponential_smooth_correction(
                    base_correction=base_correction,
                    streak_residuals=residual_tail,
                    smoothing_factor=float(model_result.diagnostics.get("bias_smoothing_factor", 0.3)),
                )
            return base_forecast + base_correction
        return base_forecast

    def train_once(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> Any:
        """B 类：仅用真实历史值训练一次基模型 + 残差修正，返回训练状态。"""
        from .feature_regression import FeatureRegressionModel

        # 训练基模型
        base_trained = FeatureRegressionModel().train_once(original_values, model_result, runtime_config, monthly_df)

        # 计算残差修正系数
        residual_alpha = float(model_result.diagnostics.get("residual_alpha", 0.0))
        residual_beta = float(model_result.diagnostics.get("residual_beta", 0.0))
        residual_correction_applied = bool(model_result.diagnostics.get("residual_correction_applied", False))

        return {
            "base_trained": base_trained,
            "residual_alpha": residual_alpha,
            "residual_beta": residual_beta,
            "residual_correction_applied": residual_correction_applied,
            "bias_streak_detected": model_result.diagnostics.get("bias_streak_detected", False),
            "bias_smoothing_factor": float(model_result.diagnostics.get("bias_smoothing_factor", 0.3)),
            "last_residual": float(model_result.residuals.dropna().iloc[-1])
            if len(model_result.residuals.dropna())
            else 0.0,
        }

    def predict_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        trained: Any,
    ) -> float:
        """B 类：基于已训练基模型 + 残差修正系数预测一步（不 retrain）。"""
        from .feature_regression import FeatureRegressionModel

        if trained is None:
            return self.forecast_step(values, model_result, runtime_config, monthly_df)

        # 用基模型的 predict_step 计算基础预测
        base_forecast = FeatureRegressionModel().predict_step(
            values,
            model_result,
            runtime_config,
            monthly_df,
            trained.get("base_trained"),
        )

        if not trained.get("residual_correction_applied", False):
            return base_forecast

        residual_alpha = float(trained.get("residual_alpha", 0.0))
        residual_beta = float(trained.get("residual_beta", 0.0))
        last_residual = float(trained.get("last_residual", 0.0))
        base_correction = residual_alpha + residual_beta * last_residual

        if trained.get("bias_streak_detected", False):
            from .bias_correction import exponential_smooth_correction

            # 用单个残差值构造 streak
            return base_forecast + exponential_smooth_correction(
                base_correction=base_correction,
                streak_residuals=[last_residual],
                smoothing_factor=float(trained.get("bias_smoothing_factor", 0.3)),
            )
        return base_forecast + base_correction
