"""
混合集成模型：按历史回测误差倒数加权，融合多模型结果以降低单模型偏差
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import extract_ensemble_weights


class HybridEnsembleModel(BaseInsightModel):
    model_key = "hybrid_ensemble"
    label = "混合集成"
    category = "ensemble"
    description = "按历史回测误差倒数加权，融合多模型结果以降低单模型偏差"
    uses_autoregression = True
    auto_register = True
    scenario_tags: list[str] = ["ensemble", "long_series", "robust"]
    preferred_sample_range: dict[str, int] = {"min": 36, "max": 200}
    recommended_for: list[str] = ["total_import", "beef_arrive", "beef_shipment"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "集成参数",
                    "fields": [
                        {
                            "key": "ensemble_max_models",
                            "label": "最大集成模型数",
                            "component": "input-number",
                            "default": 4,
                            "min": 2,
                            "max": 8,
                            "description": "参与集成的最大子模型数量",
                        },
                    ],
                },
            ]
        }

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        min_train_size = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        return monthly_df[target_col].notna().sum() >= max(min_train_size, 24)

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        from .autoregressive import AutoregressiveModel
        from .rolling_mean import RollingMeanModel
        from .seasonal_naive import SeasonalNaiveModel
        from .seasonal_trend import SeasonalTrendModel

        # 基模型都把 start_idx 设为 0，所以集成预测天然覆盖整个训练集区间
        # （不再依赖 backtest_horizon，区间由 history_window 控制）
        base_models = {
            "seasonal_naive": SeasonalNaiveModel().backtest(monthly_df, target_col, runtime_config),
            "rolling_mean": RollingMeanModel().backtest(monthly_df, target_col, runtime_config),
            "autoregressive": AutoregressiveModel().backtest(monthly_df, target_col, runtime_config),
            "seasonal_trend": SeasonalTrendModel().backtest(monthly_df, target_col, runtime_config),
        }
        valid_models = [model for model in base_models.values() if not np.isnan(model.backtest_mape)]
        if not valid_models:
            raise ValueError("混合集成缺少可用基模型")
        ensemble_max_models = max(2, int(runtime_config.get("ensemble_max_models") or 4))
        valid_models = sorted(valid_models, key=lambda item: (item.backtest_mape, item.backtest_rmse))[
            :ensemble_max_models
        ]
        weights = np.array([1.0 / max(model.backtest_mape, 0.1) for model in valid_models], dtype=float)
        weights = weights / weights.sum()
        actual_index = monthly_df[["date", target_col]].dropna().set_index("date")[target_col].index
        pred_frame = pd.DataFrame({model.model_name: model.predictions.reindex(actual_index) for model in valid_models})
        pred_series = pred_frame.mul(weights, axis=1).sum(axis=1, min_count=1)
        actual = monthly_df[["date", target_col]].dropna().set_index("date")[target_col]
        residuals = actual - pred_series
        forecast = float(sum(model.forecast * weight for model, weight in zip(valid_models, weights, strict=False)))
        diagnostics = ljung_box_test(residuals)
        diagnostics.update(
            {
                "white_noise_pass": float(abs(residuals.dropna().autocorr(lag=1)) < 0.3)
                if len(residuals.dropna()) > 2
                else np.nan,
                "model_family": "ensemble",
                "uses_autoregression": True,
                "ensemble_members": [model.model_name for model in valid_models],
                "ensemble_weights": {
                    model.model_name: float(weight) for model, weight in zip(valid_models, weights, strict=False)
                },
                "parameter_explanations": [
                    {
                        "name": "ensemble_rule",
                        "value": "inverse_mape_weight",
                        "meaning": "按历史回测误差倒数加权，误差越小权重越高",
                    },
                    {"name": "member_count", "value": len(valid_models), "meaning": "当前参与集成的基模型数量"},
                ],
            }
        )
        diagnostics["coefficients"] = extract_ensemble_weights(
            {
                model.model_name: float(weight)
                for model, weight in zip(valid_models, weights, strict=False)
            }
        )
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
        # 集成模型用最后已知值兜底（实际预测由 iterative_forecast 调用各子模型的 forecast_step）
        return values[-1]
