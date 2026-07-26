"""VAR 模型（Vector Autoregression）— 多变量联合预测，捕捉变量间动态关系。"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any

import pandas as pd
from statsmodels.tsa.api import VAR

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel, FitArtifacts

logger = logging.getLogger(__name__)


class VarSktimeModel(BaseSktimeModel):
    auto_register = True
    model_name = "var"
    label = "VAR"
    category = "multivariate"
    description = "向量自回归模型，适合多变量联合预测（如进口+到港+价格同时建模）。"
    supports_exogenous = False  # VAR 内生变量建模，不依赖外生变量
    recommended_for = ["多变量联合预测", "进口到港价格联动", "宏观指标关联分析"]
    quick_start_params = {"maxlags": 3}
    scenario_tags = ["multivariate", "correlated", "medium_term"]
    preferred_sample_range = {"min": 30, "max": 200}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "key": "model",
                    "label": "VAR 参数",
                    "fields": [
                        {
                            "key": "maxlags",
                            "label": "最大滞后阶数",
                            "type": "integer",
                            "default": 3,
                            "component": "input-number",
                            "min": 1,
                            "max": 12,
                        },
                        {
                            "key": "ic",
                            "label": "信息准则",
                            "type": "enum",
                            "default": "aic",
                            "component": "select",
                            "options": [
                                {"label": "AIC", "value": "aic"},
                                {"label": "BIC", "value": "bic"},
                                {"label": "HQIC", "value": "hqic"},
                            ],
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
        maxlags = int(options.get("maxlags") or 3)
        ic = str(options.get("ic") or "aic")

        # VAR 需要多变量数据；若只有单列，构造伪多变量（y + y.diff）
        if exogenous is not None and not exogenous.empty:
            data = pd.concat([y.rename("y"), exogenous], axis=1).dropna()
        else:
            # 单变量降级：用 y + y的滞后差分构造多变量
            y_diff = y.diff().dropna().rename("y_diff")
            data = pd.concat([y.rename("y"), y_diff], axis=1).dropna()

        if len(data) < maxlags + 2:
            # 数据太短，降低滞后阶数
            maxlags = max(1, len(data) // 3)

        model = VAR(data)
        try:
            result = model.fit(maxlags=maxlags, ic=ic)
        except Exception as _exc:
            logger.exception("Suppressed error in var")
            result = model.fit(maxlags=1)

        lag_order = result.k_ar
        fitted_values = pd.Series(result.fittedvalues.iloc[:, 0].values, index=result.fittedvalues.index, name="fitted")

        # 对齐到原始 y 的 index
        aligned_actual = y.reindex(fitted_values.index)
        metrics = self.score(aligned_actual, fitted_values)

        best_params: dict[str, object] = {"maxlags": lag_order, "ic": ic}

        # 创建一个包装器使 predict() 接口兼容
        forecaster = _VarForecaster(result, list(fh), y.index[-1], data)

        return FitArtifacts(
            model_name=self.model_name,
            label=self.label,
            forecaster=forecaster,
            best_params=best_params,
            metrics=metrics,
        )


class _VarForecaster:
    """轻量包装器，让 VAR 结果兼容 BaseSktimeModel.predict() 接口。"""

    def __init__(self, var_result: Any, fh: list[int], last_date: Any, endog_data: pd.DataFrame):
        self._result = var_result
        self._fh = fh
        self._last_date = last_date
        self._endog_data = endog_data

    def predict(self, fh: list[int] | None = None, X: Any = None) -> pd.Series:
        steps = max(fh or self._fh)
        # statsmodels VARResults.forecast(y, steps) 需要传入历史数据
        forecast = self._result.forecast(self._endog_data.values, steps=steps)
        # 取第一列（y 的预测值）
        pred = forecast[:, 0]
        # 构建日期索引
        try:
            freq = pd.infer_freq([self._last_date])
            if freq:
                dates = pd.date_range(start=self._last_date, periods=steps + 1, freq=freq)[1:]
            else:
                dates = pd.RangeIndex(start=1, stop=steps + 1)
        except Exception as _exc:
            logger.exception("Suppressed error in var")
            dates = pd.RangeIndex(start=1, stop=steps + 1)
        return pd.Series(pred, index=dates, name="y_pred")
