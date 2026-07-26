from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.naive import NaiveForecaster

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class NaiveSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "naive"
    label = "Naive"
    category = "baseline"
    description = "Naive 基线模型，适合做零配置快速对比。"
    recommended_for = ["零配置试跑", "基线对照", "新数据快速验通"]
    quick_start_params = {"strategy": "last", "sp": 1}
    scenario_tags = ["baseline", "short_series", "fast", "any_frequency"]
    preferred_sample_range = {"min": 3, "max": 999}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "Naive 参数",
                    "fields": [
                        {
                            "key": "strategy",
                            "label": "预测策略",
                            "type": "enum",
                            "default": "last",
                            "component": "select",
                            "options": [
                                {"label": "Last", "value": "last"},
                                {"label": "Mean", "value": "mean"},
                                {"label": "Drift", "value": "drift"},
                            ],
                        },
                        {
                            "key": "sp",
                            "label": "季节周期",
                            "type": "integer",
                            "default": 1,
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
        strategy = str(options.get("strategy") or "last")
        sp = int(options.get("sp") or 1)
        forecaster = NaiveForecaster(strategy=strategy, sp=sp)
        forecaster.fit(y, fh=list(fh))
        fitted = pd.Series(index=y.index, data=float(y.iloc[-1]))
        metrics = self.score(y.reindex(fitted.index), fitted)
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params={"strategy": strategy, "sp": sp},
            metrics=metrics,
        )
