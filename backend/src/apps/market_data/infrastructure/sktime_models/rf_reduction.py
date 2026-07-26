from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sktime.forecasting.compose import make_reduction

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts


class RandomForestReductionSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "rf_reduction"
    label = "Random Forest Reduction"
    category = "machine_learning"
    description = "基于滞后特征的随机森林时序回归，适合存在非线性关系与外生变量的业务序列。"
    supports_exogenous = True
    recommended_for = ["多因子驱动预测", "非线性模式", "希望引入外生变量"]
    quick_start_params = {"window_length": 12, "strategy": "recursive", "n_estimators": 300, "random_state": 42}
    scenario_tags = ["long_series", "monthly", "weekly", "daily", "trend"]
    preferred_sample_range = {"min": 24, "max": 999}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "随机森林参数",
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
                        {
                            "key": "n_estimators",
                            "label": "树数量",
                            "type": "integer",
                            "default": 300,
                            "component": "input-number",
                            "min": 50,
                            "max": 1000,
                        },
                        {
                            "key": "max_depth",
                            "label": "最大深度",
                            "type": "integer",
                            "default": 8,
                            "component": "input-number",
                            "min": 2,
                            "max": 32,
                        },
                        {
                            "key": "random_state",
                            "label": "随机种子",
                            "type": "integer",
                            "default": 42,
                            "component": "input-number",
                            "min": 0,
                            "max": 9999,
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
        n_estimators = int(options.get("n_estimators") or 300)
        max_depth = int(options.get("max_depth") or 8)
        random_state = int(options.get("random_state") or 42)
        regressor = RandomForestRegressor(
            n_estimators=max(50, n_estimators),
            max_depth=max(2, max_depth),
            random_state=random_state,
            n_jobs=1,
        )
        forecaster = make_reduction(
            regressor,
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
                "n_estimators": max(50, n_estimators),
                "max_depth": max(2, max_depth),
                "random_state": random_state,
            },
            metrics=metrics,
        )
