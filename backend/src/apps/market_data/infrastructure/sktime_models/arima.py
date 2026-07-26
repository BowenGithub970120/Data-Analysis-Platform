from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.arima import AutoARIMA

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class ArimaSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "arima"
    label = "ARIMA"
    category = "statistical"
    description = "自回归移动平均模型，适合平稳单变量序列。"
    recommended_for = ["短中期单变量预测", "样本量中等", "需要稳健基准模型"]
    quick_start_params = {"seasonal": False, "sp": 1}
    scenario_tags = ["short_series", "non_seasonal", "baseline", "monthly", "quarterly"]
    preferred_sample_range = {"min": 12, "max": 72}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "ARIMA 参数",
                    "fields": [
                        {
                            "key": "seasonal",
                            "label": "季节性",
                            "type": "boolean",
                            "default": False,
                            "component": "switch",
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
        seasonal = bool(options.get("seasonal", False))
        sp = int(options.get("sp", 1) or 1)
        forecaster = AutoARIMA(
            seasonal=seasonal,
            suppress_warnings=True,
            error_action="ignore",
            sp=sp,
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
        order = getattr(forecaster, "_forecaster", None)
        best_params: dict[str, Any] = {
            "order": getattr(order, "order", None),
            "seasonal_order": getattr(order, "seasonal_order", None),
            "sp": sp,
            "seasonal": seasonal,
        }
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params=best_params,
            metrics=metrics,
        )
