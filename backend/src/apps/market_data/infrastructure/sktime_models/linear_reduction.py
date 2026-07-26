from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sklearn.linear_model import LinearRegression
from sktime.forecasting.compose import make_reduction

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class LinearReductionSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "linear_reduction"
    label = "Linear Reduction"
    category = "machine_learning"
    description = "基于滞后特征的线性回归时序模型，适合作为外生变量驱动预测的轻量可解释基线。"
    supports_exogenous = True
    recommended_for = ["外生变量驱动", "需要可解释基线", "中长期业务回归预测"]
    quick_start_params = {"window_length": 12, "strategy": "recursive"}
    scenario_tags = ["mid_series", "long_series", "monthly", "quarterly", "trend"]
    preferred_sample_range = {"min": 18, "max": 999}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "线性回归参数",
                    "fields": [
                        {
                            "key": "window_length",
                            "label": "滞后窗口",
                            "type": "integer",
                            "default": 12,
                            "component": "input-number",
                            "min": 3,
                            "max": 48,
                        },
                        {
                            "key": "strategy",
                            "label": "递推策略",
                            "type": "enum",
                            "default": "recursive",
                            "component": "select",
                            "options": [
                                {"label": "Recursive", "value": "recursive"},
                                {"label": "Direct", "value": "direct"},
                            ],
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
        window_length = int(options.get("window_length") or 12)
        strategy = str(options.get("strategy") or "recursive")
        forecaster = make_reduction(
            LinearRegression(),
            window_length=max(3, window_length),
            strategy="direct" if strategy == "direct" else "recursive",
        )
        forecaster.fit(y, X=exogenous, fh=list(fh))
        fitted_artifacts = FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params={},
            metrics={},
        )
        fitted = self.get_fitted_values(fitted_artifacts, y, exogenous)
        metrics = self.score(y.reindex(fitted.index), fitted)
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params={
                "window_length": max(3, window_length),
                "strategy": "direct" if strategy == "direct" else "recursive",
            },
            metrics=metrics,
        )
