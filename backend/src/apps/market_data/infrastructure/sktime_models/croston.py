from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.croston import Croston

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class CrostonSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "croston"
    label = "Croston"
    category = "intermittent_demand"
    description = "Croston 间歇需求模型，适合零值较多、间断发生的采购与补货序列。"
    recommended_for = ["间歇性需求", "大量零值或停滞期", "补货/库存节奏判断"]
    quick_start_params = {"smoothing": 0.1}
    scenario_tags = ["short_series", "baseline", "monthly", "quarterly", "intermittent"]
    preferred_sample_range = {"min": 8, "max": 120}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "Croston 参数",
                    "fields": [
                        {
                            "key": "smoothing",
                            "label": "平滑系数",
                            "type": "number",
                            "default": 0.1,
                            "component": "input-number",
                            "min": 0.01,
                            "max": 0.99,
                            "step": 0.01,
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
        smoothing = float(options.get("smoothing") or 0.1)
        forecaster = Croston(smoothing=max(0.01, min(0.99, smoothing)))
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
            best_params={"smoothing": max(0.01, min(0.99, smoothing))},
            metrics=metrics,
        )
