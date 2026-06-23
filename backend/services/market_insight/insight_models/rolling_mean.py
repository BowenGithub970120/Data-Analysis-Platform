"""
滚动均值模型：使用最近若干期的平均值平滑短期波动后进行预测
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import info_coefficients


class RollingMeanModel(BaseInsightModel):
    model_key = "rolling_mean"
    label = "滚动均值"
    category = "moving_average"
    description = "使用最近若干期的平均值平滑短期波动后进行预测"
    uses_autoregression = False
    auto_register = True
    scenario_tags: list[str] = ["baseline", "trending", "smooth"]
    preferred_sample_range: dict[str, int] = {"min": 12, "max": 60}
    recommended_for: list[str] = ["total_import", "beef_arrive"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "窗口参数",
                    "fields": [
                        {
                            "key": "rolling_mean_window",
                            "label": "滚动窗口",
                            "component": "input-number",
                            "default": 3,
                            "min": 2,
                            "max": 12,
                            "description": "移动平均窗口大小（期数）",
                        },
                    ],
                },
            ]
        }

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        df = monthly_df[["date", target_col]].dropna().copy()
        window = int(runtime_config.get("rolling_mean_window") or DEFAULT_RUNTIME_CONFIG["rolling_mean_window"])
        preds = []
        # 从 0 开始，让拟合线覆盖整个训练集
        # i < window 时使用全部已有样本的均值占位
        start_idx = 0
        for i in range(start_idx, len(df)):
            if i >= window:
                pred_val = float(df.iloc[i - window : i][target_col].mean())
            else:
                pred_val = float(df.iloc[: i + 1][target_col].mean()) if i >= 0 else 0.0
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
                "model_family": "moving_average",
                "uses_autoregression": False,
                "parameter_explanations": [
                    {
                        "name": "rolling_window",
                        "value": window,
                        "meaning": "使用最近若干期的平均值平滑短期波动后进行预测",
                    }
                ],
            }
        )
        diagnostics["coefficients"] = info_coefficients("滚动窗口 (w)", float(window))
        forecast = float(df[target_col].tail(window).mean())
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
        window = int(runtime_config.get("rolling_mean_window") or DEFAULT_RUNTIME_CONFIG["rolling_mean_window"])
        return float(np.mean(values[-window:] if len(values) >= window else values))
