from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.arima import AutoARIMA

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class SarimaSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "sarima"
    label = "SARIMA"
    category = "seasonal_statistical"
    description = "季节性 ARIMA，适合月度/季度季节模式。"
    recommended_for = ["存在明显季节性", "月度季度数据", "中期趋势外推"]
    quick_start_params = {"sp": 12}
    scenario_tags = ["seasonal", "monthly", "quarterly", "mid_series"]
    preferred_sample_range = {"min": 18, "max": 120}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "SARIMA 参数",
                    "fields": [
                        {
                            "key": "sp",
                            "label": "季节周期",
                            "type": "integer",
                            "default": 12,
                            "component": "input-number",
                            "min": 2,
                            "max": 24,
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
        seasonal_period = int(options.get("sp") or max(2, min(12, max(2, len(y) // 3))))
        forecaster = AutoARIMA(
            seasonal=True,
            sp=seasonal_period,
            suppress_warnings=True,
            error_action="ignore",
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
        inner = getattr(forecaster, "_forecaster", None)
        best_params: dict[str, Any] = {
            "order": getattr(inner, "order", None),
            "seasonal_order": getattr(inner, "seasonal_order", None),
            "sp": seasonal_period,
        }
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params=best_params,
            metrics=metrics,
        )
