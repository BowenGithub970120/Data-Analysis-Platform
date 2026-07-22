"""
混合集成模型：按历史回测误差倒数加权，融合多模型结果以降低单模型偏差

基模型通过注册表动态发现：所有注册的预测模型（排除自身、元模型和包装器）
均自动作为候选基模型参与集成。
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel, insight_registry
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import extract_ensemble_weights

logger = logging.getLogger(__name__)

# 不应作为基模型的 key（元模型 / 包装器 / 自身）
_NON_BASE_MODEL_KEYS: frozenset[str] = frozenset(
    {
        "hybrid_ensemble",
        "anomaly_detection",
        "residual_corrected_regression",
        "bias_correction",
        "diagnostics_coefficients",
    }
)


def _get_base_model_keys() -> list[str]:
    """从注册表动态获取所有可用的预测模型 key，排除元模型/包装器/自身。"""
    try:
        all_models = insight_registry.list_models()
    except Exception as e:
        logger.exception("Unexpected error in hybrid_ensemble")

        logger.warning("无法获取注册表模型列表，回退到最小基模型集合")
        return ["autoregressive", "seasonal_trend"]

    base_keys: list[str] = []
    for entry in all_models:
        if entry.key in _NON_BASE_MODEL_KEYS:
            continue
        if entry.category in ("meta", "wrapper", "diagnostics"):
            continue
        if entry.model_cls is None:
            continue
        base_keys.append(entry.key)

    # 兜底：至少保证有两个基模型（如果注册表有足够模型）
    if len(base_keys) < 2:
        logger.warning("注册表中可用基模型不足（%d 个），集成效果可能受限", len(base_keys))

    return base_keys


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
        # 动态发现所有注册的预测模型作为基模型
        base_keys = _get_base_model_keys()
        base_models: dict[str, ModelResult] = {}

        for key in base_keys:
            try:
                instance = insight_registry.build(key)
                result = instance.backtest(monthly_df, target_col, runtime_config)
                base_models[key] = result
            except Exception as e:
                logger.exception("Unexpected error in hybrid_ensemble")

                logger.warning("集成基模型 %s 回测失败，已跳过", key, exc_info=True)
                continue

        if not base_models:
            # 极端回退：至少尝试 autoregressive 和 seasonal_trend
            from .autoregressive import AutoregressiveModel
            from .seasonal_trend import SeasonalTrendModel

            for name, cls in [
                ("autoregressive", AutoregressiveModel),
                ("seasonal_trend", SeasonalTrendModel),
            ]:
                try:
                    base_models[name] = cls().backtest(monthly_df, target_col, runtime_config)
                except Exception as e:
                    logger.exception("Unexpected error in hybrid_ensemble")

                    continue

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
            {model.model_name: float(weight) for model, weight in zip(valid_models, weights, strict=False)}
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
