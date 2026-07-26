from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.exp_smoothing import ExponentialSmoothing

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class HoltWintersSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "holt_winters"
    label = "Holt-Winters"
    category = "exponential_smoothing"
    description = "Holt-Winters 三次指数平滑，适合趋势与稳定季节性并存的业务序列。"
    recommended_for = ["月度/季度业务预测", "趋势 + 季节性并存", "需要稳定可解释结果"]
    quick_start_params = {"trend": "add", "seasonal": "add", "sp": 12}
    scenario_tags = ["seasonal", "trend", "monthly", "quarterly", "mid_series"]
    preferred_sample_range = {"min": 18, "max": 120}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "Holt-Winters 参数",
                    "fields": [
                        {
                            "key": "trend",
                            "label": "趋势项",
                            "type": "enum",
                            "default": "add",
                            "component": "select",
                            "options": [
                                {"label": "加性", "value": "add"},
                                {"label": "乘性", "value": "mul"},
                                {"label": "关闭", "value": "none"},
                            ],
                        },
                        {
                            "key": "seasonal",
                            "label": "季节项",
                            "type": "enum",
                            "default": "add",
                            "component": "select",
                            "options": [
                                {"label": "加性", "value": "add"},
                                {"label": "乘性", "value": "mul"},
                                {"label": "关闭", "value": "none"},
                            ],
                        },
                        {
                            "key": "sp",
                            "label": "季节周期",
                            "type": "integer",
                            "default": 12,
                            "component": "input-number",
                            "min": 1,
                            "max": 36,
                        },
                    ],
                }
            ]
        }

    def fit(
        self,
        y: pd.Series,
        fh: Iterable[int],
        exogenous: pd.DataFrame | None = None,
        params: dict[str, Any] | None = None,
    ) -> FitArtifacts:
        options = params or {}
        trend = str(options.get("trend") or "add")
        seasonal = str(options.get("seasonal") or "add")
        sp = int(options.get("sp") or 12)
        forecaster = ExponentialSmoothing(
            trend=None if trend == "none" else trend,
            seasonal=None if seasonal == "none" else seasonal,
            sp=max(1, sp),
        )
        forecaster.fit(y, fh=list(fh))
        fitted_artifacts = FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params={},
            metrics={},
        )
        fitted = self.get_fitted_values(fitted_artifacts, y)
        metrics = self.score(y.reindex(fitted.index), fitted)
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params={"trend": trend, "seasonal": seasonal, "sp": max(1, sp)},
            metrics=metrics,
        )
