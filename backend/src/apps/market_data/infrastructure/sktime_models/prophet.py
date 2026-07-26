from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.fbprophet import Prophet

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class ProphetSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "prophet"
    label = "Prophet"
    category = "trend_decomposition"
    description = "节假日/趋势友好的可加模型封装。"
    supports_exogenous = True
    recommended_for = ["趋势拐点明显", "存在节日效应", "需要可解释趋势分解"]
    quick_start_params = {"yearly_seasonality": True, "weekly_seasonality": False, "daily_seasonality": False}
    scenario_tags = ["trend", "long_series", "daily", "weekly", "holiday"]
    preferred_sample_range = {"min": 20, "max": 240}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "Prophet 参数",
                    "fields": [
                        {
                            "key": "yearly_seasonality",
                            "label": "年度季节性",
                            "type": "boolean",
                            "default": True,
                            "component": "switch",
                        },
                        {
                            "key": "weekly_seasonality",
                            "label": "周季节性",
                            "type": "boolean",
                            "default": False,
                            "component": "switch",
                        },
                        {
                            "key": "daily_seasonality",
                            "label": "日季节性",
                            "type": "boolean",
                            "default": False,
                            "component": "switch",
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
        forecaster = Prophet(
            yearly_seasonality=bool(options.get("yearly_seasonality", True)),
            weekly_seasonality=bool(options.get("weekly_seasonality", False)),
            daily_seasonality=bool(options.get("daily_seasonality", False)),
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
        best_params: dict[str, object] = {
            "yearly_seasonality": bool(options.get("yearly_seasonality", True)),
            "weekly_seasonality": bool(options.get("weekly_seasonality", False)),
            "daily_seasonality": bool(options.get("daily_seasonality", False)),
        }
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params=best_params,
            metrics=metrics,
        )
