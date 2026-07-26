"""TBATS 模型 — 多重季节性时序预测（Trigonometric seasonality, Box-Cox transformation, ARMA errors, Trend and Seasonal components）。"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sktime.forecasting.tbats import TBATS

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class TbatsSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "tbats"
    label = "TBATS"
    category = "advanced"
    description = "多重季节性模型，适合日/周/年等多周期叠加的复杂季节性数据。"
    recommended_for = ["多重季节性", "日周年叠加", "电力/交通预测"]
    quick_start_params = {"sp": 12}
    scenario_tags = ["multi_seasonal", "complex_seasonal", "trend", "robust"]
    preferred_sample_range = {"min": 24, "max": 300}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "TBATS 参数",
                    "fields": [
                        {
                            "key": "sp",
                            "label": "主季节周期",
                            "type": "integer",
                            "default": 12,
                            "component": "input-number",
                            "min": 2,
                            "max": 365,
                        },
                        {
                            "key": "use_box_cox",
                            "label": "Box-Cox 变换",
                            "type": "boolean",
                            "default": True,
                            "component": "switch",
                        },
                        {
                            "key": "use_trend",
                            "label": "包含趋势",
                            "type": "boolean",
                            "default": True,
                            "component": "switch",
                        },
                        {
                            "key": "use_damped_trend",
                            "label": "阻尼趋势",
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
        sp = int(options.get("sp") or 12)
        use_box_cox = options.get("use_box_cox", True)
        use_trend = options.get("use_trend", True)
        use_damped_trend = options.get("use_damped_trend", False)

        # TBATS 对短序列降低季节周期
        if len(y) < 2 * sp:
            sp = max(2, len(y) // 2)

        forecaster = TBATS(
            sp=sp,
            use_box_cox=use_box_cox,
            use_trend=use_trend,
            use_damped_trend=use_damped_trend,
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
        best_params: dict[str, object] = {
            "sp": sp,
            "use_box_cox": use_box_cox,
            "use_trend": use_trend,
            "use_damped_trend": use_damped_trend,
        }
        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params=best_params,
            metrics=metrics,
        )
