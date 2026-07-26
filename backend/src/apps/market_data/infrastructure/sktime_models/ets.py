from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.ets import AutoETS

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class EtsSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "ets"
    label = "ETS"
    category = "exponential_smoothing"
    description = "指数平滑模型，适合趋势和季节平滑场景。"
    recommended_for = ["趋势平滑", "季节性缓变数据", "运营分析月报"]
    quick_start_params = {"sp": 12}
    scenario_tags = ["seasonal", "trend", "smooth", "monthly", "quarterly"]
    preferred_sample_range = {"min": 12, "max": 96}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "ETS 参数",
                    "fields": [
                        {
                            "key": "sp",
                            "label": "季节周期",
                            "type": "integer",
                            "default": 12,
                            "component": "input-number",
                            "min": 1,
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
        forecaster = AutoETS(auto=True, sp=seasonal_period, n_jobs=1)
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
        best_params: dict[str, object] = {"sp": seasonal_period}
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params=best_params,
            metrics=metrics,
        )
