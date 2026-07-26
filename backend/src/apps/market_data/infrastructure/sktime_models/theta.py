from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.theta import ThetaForecaster

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class ThetaSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "theta"
    label = "Theta"
    category = "baseline"
    description = "Theta 经典基线模型，适合快速稳健预测。"
    recommended_for = ["快速试跑", "小样本稳健基线", "对比评估"]
    quick_start_params = {"sp": 12}
    scenario_tags = ["short_series", "baseline", "trend", "monthly"]
    preferred_sample_range = {"min": 8, "max": 60}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "Theta 参数",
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
        requested_sp = int(options.get("sp") or (1 if len(y) < 12 else 12))
        seasonal_period = requested_sp if requested_sp <= max(1, len(y) // 2) else 1
        forecaster = ThetaForecaster(sp=seasonal_period)
        forecaster.fit(y, fh=list(fh))
        fitted = pd.Series(index=y.index, data=float(y.iloc[-1]))
        metrics = self.score(y.reindex(fitted.index), fitted)
        best_params: dict[str, object] = {"sp": seasonal_period}
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params=best_params,
            metrics=metrics,
        )
