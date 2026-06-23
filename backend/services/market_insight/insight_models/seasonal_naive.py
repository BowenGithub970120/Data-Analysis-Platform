"""
季节性朴素模型：用上一季节周期对应月份实际值作为当前月份预测基准
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import info_coefficients


class SeasonalNaiveModel(BaseInsightModel):
    model_key = "seasonal_naive"
    label = "季节性朴素"
    category = "seasonal_baseline"
    description = "使用上一季节周期对应月份实际值作为当前月份预测基准"
    uses_autoregression = False
    auto_register = True
    scenario_tags: list[str] = ["seasonal", "baseline", "short_series"]
    preferred_sample_range: dict[str, int] = {"min": 12, "max": 60}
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
            ]
        }

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        df = monthly_df[["date", target_col]].dropna().copy()
        seasonal_period = int(runtime_config.get("seasonal_period") or DEFAULT_RUNTIME_CONFIG["seasonal_period"])
        preds = []
        # 从 0 开始，让拟合线覆盖整个训练集
        # i < seasonal_period 时使用首值占位（季节性回看不出来的早期阶段）
        first_value = float(df[target_col].iloc[0]) if len(df) > 0 else 0.0
        start_idx = 0
        for i in range(start_idx, len(df)):
            if i >= seasonal_period:
                pred_val = float(df.iloc[i - seasonal_period][target_col])
            else:
                pred_val = first_value
            preds.append((df.iloc[i]["date"], pred_val))
        pred_series = pd.Series({d: v for d, v in preds}, name="pred")
        actual = df.set_index("date")[target_col]
        residuals = actual - pred_series
        diagnostics = ljung_box_test(residuals)
        diagnostics.update(
            {
                "white_noise_pass": float(abs(residuals.dropna().autocorr(lag=1)) < 0.3)
                if len(residuals.dropna()) > 2
                else np.nan,
                "model_family": "seasonal_baseline",
                "uses_autoregression": False,
                "parameter_explanations": [
                    {
                        "name": "season_lag",
                        "value": seasonal_period,
                        "meaning": "使用上一季节周期对应月份实际值作为当前月份预测基准",
                    }
                ],
            }
        )
        diagnostics["coefficients"] = info_coefficients("季节周期 (s)", float(seasonal_period))
        forecast = (
            float(df[target_col].iloc[-seasonal_period])
            if len(df) >= seasonal_period
            else float(df[target_col].iloc[-1])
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
        seasonal_period = int(runtime_config.get("seasonal_period") or DEFAULT_RUNTIME_CONFIG["seasonal_period"])
        return values[-seasonal_period] if len(values) >= seasonal_period else values[-1]
