"""
ARIMA 模型：非季节性自回归移动平均
使用 Rolling TS CV 自动选阶 + statsmodels ARIMA 拟合
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

from backend.services.analysis_engine.cv_order import cv_select_arima_order

from ..constants import ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import extract_arima_coefficients

logger = logging.getLogger(__name__)


class ArimaModel(BaseInsightModel):
    model_key = "arima"
    label = "ARIMA"
    category = "arima"
    description = "ARIMA(p,d,q) 非季节性自回归移动平均，自动 AIC 定阶，适合平稳或差分后平稳的序列"
    uses_autoregression = True
    auto_register = True
    scenario_tags: list[str] = ["short_term", "trend", "stationary", "autocorrelated"]
    preferred_sample_range: dict[str, int] = {"min": 24, "max": 180}
    recommended_for: list[str] = ["total_import", "beef_arrive"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "模型参数",
                    "fields": [
                        {
                            "key": "max_p",
                            "label": "最大 AR 阶数",
                            "component": "input-number",
                            "default": 5,
                            "min": 0,
                            "max": 12,
                            "description": "auto_arima 搜索的最大自回归阶数 p",
                        },
                        {
                            "key": "max_d",
                            "label": "最大差分阶数",
                            "component": "input-number",
                            "default": 2,
                            "min": 0,
                            "max": 3,
                            "description": "auto_arima 搜索的最大差分阶数 d",
                        },
                        {
                            "key": "max_q",
                            "label": "最大 MA 阶数",
                            "component": "input-number",
                            "default": 5,
                            "min": 0,
                            "max": 12,
                            "description": "auto_arima 搜索的最大移动平均阶数 q",
                        },
                    ],
                }
            ]
        }

    def _auto_order(self, series: np.ndarray, max_p: int, max_d: int, max_q: int) -> tuple:
        """Rolling TS CV 选阶：生成候选阶数，用 cv_select_arima_order 选最优。"""
        n = len(series)

        # 生成候选阶数（覆盖 p/d/q 全范围，确保 ARIMA(1,0,0) 等简单模型也参与 CV 比较）
        # 修复: p/q 添加中间值 1，d 添加 0
        p_candidates = sorted({0, 1, min(2, max_p)})
        d_candidates = sorted({0, min(1, max_d)})
        q_candidates = sorted({0, 1, min(2, max_q)})

        candidate_orders: list[tuple[int, int, int]] = []
        for p in p_candidates:
            for d in d_candidates:
                for q in q_candidates:
                    if p == 0 and q == 0:
                        continue
                    if p + d + q > n // 2:
                        continue
                    candidate_orders.append((p, d, q))

        if not candidate_orders:
            return (1, 0, 0)

        return cv_select_arima_order(series, candidate_orders, fallback_order=(1, 0, 0))

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        import warnings

        model_params = runtime_config.get("model_params", {}) or {}
        max_p = int(model_params.get("max_p", 5))
        max_d = int(model_params.get("max_d", 2))
        max_q = int(model_params.get("max_q", 5))

        df = monthly_df[["date", target_col]].dropna().copy()
        series = df[target_col].values
        dates = df["date"].values

        # 自动定阶（全量数据）
        order = self._auto_order(series, max_p, max_d, max_q)
        p, d, q = order

        # 拟合起点：从 0 开始，覆盖整个训练集（用 history_window 控制）
        # 早期样本不足时由 try/except fallback 兜底（用 series[0] 占位）
        start_idx = 0

        preds: dict[Any, float] = {}
        for i in range(start_idx, len(series)):
            train_series = series[:i]
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    model = ARIMA(train_series, order=order)
                    fitted = model.fit(method_kwargs={"maxiter": 500})
                preds[dates[i]] = float(fitted.forecast(steps=1)[0])
            except Exception as e:
                logger.warning("Unexpected error in arima: %s", e)

                preds[dates[i]] = float(train_series[-1]) if len(train_series) > 0 else float(series[0])

        pred_series = pd.Series(preds, name="pred")
        actual = df.set_index("date")[target_col]
        residuals = actual - pred_series

        # 全量拟合获取最终预测
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                final_model = ARIMA(series, order=order)
                final_fitted = final_model.fit(method_kwargs={"maxiter": 500})
            forecast = float(final_fitted.forecast(steps=1)[0])
        except Exception as e:
            logger.warning("Unexpected error in arima: %s", e)

            forecast = float(series[-1])

        diagnostics = {
            "order_p": p,
            "order_d": d,
            "order_q": q,
            "model_family": "arima",
            "uses_autoregression": True,
            "order_selection_method": "rolling_ts_cv",
            "white_noise_pass": 0,
            "parameter_explanations": [
                {"name": "p (AR阶数)", "value": p, "meaning": "自回归项数，模型用前 p 期的观测值预测当前值"},
                {"name": "d (差分阶数)", "value": d, "meaning": "使序列平稳所需的差分次数"},
                {"name": "q (MA阶数)", "value": q, "meaning": "移动平均项数，模型用前 q 期的预测误差修正当前预测"},
            ],
        }
        if "final_fitted" in locals() and final_fitted is not None:
            try:
                diagnostics["coefficients"] = extract_arima_coefficients(final_fitted)
            except Exception as e:
                logger.warning("Unexpected error in arima: %s", e)

                pass
        diagnostics.setdefault("coefficients", [])

        lb_result = ljung_box_test(residuals)
        diagnostics.update(lb_result)

        return ModelResult(
            model_name=self.label,
            forecast=forecast,
            backtest_mape=calc_mape(actual, pred_series),
            backtest_mae=calc_mae(actual, pred_series),
            backtest_rmse=calc_rmse(actual, pred_series),
            predictions=pred_series,
            residuals=residuals,
            diagnostics=diagnostics,
        )

    def forecast_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> float:
        import warnings

        p = int(model_result.diagnostics.get("order_p", 1))
        d = int(model_result.diagnostics.get("order_d", 0))
        q = int(model_result.diagnostics.get("order_q", 0))

        series = np.array(values, dtype=float)

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = ARIMA(series, order=(p, d, q))
                fitted = model.fit(method_kwargs={"maxiter": 500})
            return float(fitted.forecast(steps=1)[0])
        except Exception as e:
            logger.warning("Unexpected error in arima: %s", e)

            return float(series[-1])

    def forecast_direct(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        horizon: int,
    ) -> list[float]:
        """A 类：ARIMA 一次性外推 horizon 步。仅用真实历史值 fit 一次。"""
        import warnings

        p = int(model_result.diagnostics.get("order_p", 1))
        d = int(model_result.diagnostics.get("order_d", 0))
        q = int(model_result.diagnostics.get("order_q", 0))

        series = np.array(original_values, dtype=float)

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fitted_model = ARIMA(series, order=(p, d, q))
                fitted = fitted_model.fit(method_kwargs={"maxiter": 500})
            forecasts = fitted.forecast(steps=horizon)
            return [float(v) for v in forecasts]
        except Exception as e:
            logger.warning("Unexpected error in arima: %s", e)

            return self._fallback_recursive(original_values, model_result, runtime_config, monthly_df, horizon)


# pre-commit test
