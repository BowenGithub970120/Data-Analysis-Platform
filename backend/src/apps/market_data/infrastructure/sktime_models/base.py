from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import pandas as pd

from backend.src.apps.market_insight.infrastructure.analysis_engine.metrics import score_series as _score_series


@dataclass
class FitArtifacts:
    model_name: str
    label: str
    forecaster: Any
    best_params: dict[str, Any]
    metrics: dict[str, float | str | None]
    fitted_values: pd.Series | None = None


class BaseSktimeModel(ABC):
    model_name: str = "base"
    label: str = "Base"
    category: str = "general"
    description: str = ""
    supports_exogenous: bool = False
    auto_register: bool = False
    scenario_tags: list[str] = []
    preferred_sample_range: dict[str, int] = {}

    @classmethod
    def get_model_info(cls) -> dict[str, Any]:
        return {
            "key": cls.model_name,
            "label": cls.label,
            "description": cls.description,
            "category": cls.category,
            "supports_auto_tune": True,
            "supports_exogenous": cls.supports_exogenous,
            "recommended_for": getattr(cls, "recommended_for", []),
            "quick_start_params": getattr(cls, "quick_start_params", {}),
            "scenario_tags": getattr(cls, "scenario_tags", []),
            "preferred_sample_range": getattr(cls, "preferred_sample_range", {}),
        }

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "training",
                    "label": "训练参数",
                    "fields": [
                        {
                            "key": "forecast_horizon",
                            "label": "预测步长",
                            "type": "integer",
                            "required": True,
                            "default": 6,
                            "component": "input-number",
                            "min": 1,
                            "max": 36,
                        },
                        {
                            "key": "frequency",
                            "label": "频率",
                            "type": "enum",
                            "required": True,
                            "default": "M",
                            "component": "select",
                            "options": [
                                {"label": "月度(M)", "value": "M"},
                                {"label": "季度(Q)", "value": "Q"},
                                {"label": "年度(Y)", "value": "Y"},
                            ],
                        },
                    ],
                }
            ]
        }

    @abstractmethod
    def fit(
        self,
        y: pd.Series,
        fh: Iterable[int],
        exogenous: pd.DataFrame | None = None,
        params: dict[str, Any] | None = None,
    ) -> FitArtifacts:
        raise NotImplementedError

    def predict(
        self,
        artifacts: FitArtifacts,
        fh: Iterable[int],
        exogenous: pd.DataFrame | None = None,
    ) -> pd.Series:
        return artifacts.forecaster.predict(fh=list(fh), X=exogenous)

    def predict_interval(
        self,
        artifacts: FitArtifacts,
        fh: Iterable[int],
        exogenous: pd.DataFrame | None = None,
        coverage: float = 0.9,
    ) -> pd.DataFrame:
        forecaster = artifacts.forecaster
        if hasattr(forecaster, "predict_interval"):
            try:
                interval = forecaster.predict_interval(fh=list(fh), X=exogenous, coverage=[coverage])
                interval = interval.copy()
                if isinstance(interval.columns, pd.MultiIndex):
                    interval.columns = [str(item[-1]) for item in interval.columns.to_flat_index()]
                return interval
            except (NotImplementedError, AttributeError, TypeError, ValueError):
                pass
        prediction = self.predict(artifacts, fh, exogenous)
        return pd.DataFrame({"lower": prediction, "upper": prediction}, index=prediction.index)

    def get_fitted_values(
        self,
        artifacts: FitArtifacts,
        y: pd.Series,
        exogenous: pd.DataFrame | None = None,
    ) -> pd.Series:
        if artifacts.fitted_values is not None:
            return artifacts.fitted_values
        forecaster = artifacts.forecaster
        if hasattr(forecaster, "predict_residuals"):
            try:
                residuals = forecaster.predict_residuals(y=y, X=exogenous)
                residuals = residuals.reindex(y.index)
                fitted = y - residuals
                return fitted.dropna()
            except (NotImplementedError, AttributeError, TypeError, ValueError):
                pass
        if hasattr(forecaster, "predict_in_sample"):
            try:
                fitted = forecaster.predict_in_sample(X=exogenous)
                return fitted.dropna()
            except (NotImplementedError, AttributeError, TypeError, ValueError):
                pass
        return y.copy()

    def score(self, actual: pd.Series, predicted: pd.Series) -> dict[str, float | str | None]:
        result = _score_series(actual, predicted)
        # 共享层返回 np.nan → 转为 None 保持向后兼容
        cleaned: dict[str, float | str | None] = {}
        for k, v in result.items():
            if isinstance(v, dict):
                # segment_mape 等嵌套字典直接透传
                cleaned[k] = v  # type: ignore[assignment]
            elif isinstance(v, str):
                # trend_signal 等字符串直接透传
                cleaned[k] = v  # type: ignore[assignment]
            elif pd.isna(v):
                cleaned[k] = None
            else:
                cleaned[k] = v  # type: ignore[assignment]
        return cleaned

    def evaluate(self, actual: pd.Series, predicted: pd.Series) -> dict[str, float | str | None]:
        return self.score(actual, predicted)
