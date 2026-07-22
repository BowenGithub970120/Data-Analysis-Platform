"""
SARIMAX 模型：带外生变量的季节性自回归移动平均
使用 Rolling TS CV 自动选阶 + statsmodels SARIMAX（启用 exog + seasonal_order）
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from backend.services.analysis_engine.cv_order import cv_select_sarima_order

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from ._exog_utils import get_exog_columns
from .diagnostics_coefficients import extract_arima_coefficients

logger = logging.getLogger(__name__)


class SarimaxModel(BaseInsightModel):
    model_key = "sarimax"
    label = "SARIMAX"
    category = "arima"
    description = (
        "SARIMAX(p,d,q)(P,D,Q,s) 带外生变量的季节性自回归移动平均，自动 AIC 定阶，适合有季节性且有多维特征的序列"
    )
    uses_autoregression = True
    requires_exogenous = "auto"
    auto_register = True
    scenario_tags: list[str] = ["seasonal", "exogenous", "feature_rich", "autocorrelated"]
    preferred_sample_range: dict[str, int] = {"min": 36, "max": 180}
    recommended_for: list[str] = ["total_import", "beef_arrive"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "非季节性参数",
                    "fields": [
                        {
                            "key": "max_p",
                            "label": "最大 AR 阶数 p",
                            "component": "input-number",
                            "default": 2,
                            "min": 0,
                            "max": 4,
                            "description": "非季节性自回归阶数上限",
                        },
                        {
                            "key": "max_d",
                            "label": "最大差分阶数 d",
                            "component": "input-number",
                            "default": 1,
                            "min": 0,
                            "max": 2,
                            "description": "非季节性差分阶数上限",
                        },
                        {
                            "key": "max_q",
                            "label": "最大 MA 阶数 q",
                            "component": "input-number",
                            "default": 2,
                            "min": 0,
                            "max": 4,
                            "description": "非季节性移动平均阶数上限",
                        },
                    ],
                },
                {
                    "name": "季节性参数",
                    "fields": [
                        {
                            "key": "max_P",
                            "label": "最大季节 AR 阶数 P",
                            "component": "input-number",
                            "default": 1,
                            "min": 0,
                            "max": 2,
                            "description": "季节性自回归阶数上限",
                        },
                        {
                            "key": "max_D",
                            "label": "最大季节差分阶数 D",
                            "component": "input-number",
                            "default": 1,
                            "min": 0,
                            "max": 1,
                            "description": "季节性差分阶数上限",
                        },
                        {
                            "key": "max_Q",
                            "label": "最大季节 MA 阶数 Q",
                            "component": "input-number",
                            "default": 1,
                            "min": 0,
                            "max": 2,
                            "description": "季节性移动平均阶数上限",
                        },
                        {
                            "key": "seasonal_period",
                            "label": "季节周期 s",
                            "component": "input-number",
                            "default": 12,
                            "min": 2,
                            "max": 24,
                            "description": "季节周期长度，月度数据通常为12",
                        },
                    ],
                },
            ]
        }

    def _auto_order(
        self,
        endog: np.ndarray,
        max_p: int,
        max_d: int,
        max_q: int,
        max_P: int,
        max_D: int,
        max_Q: int,
        s: int,
    ) -> tuple:
        """
        Rolling TS CV 选阶：生成候选阶数，用 cv_select_sarima_order 选最优。

        注意：
        - cv_select_sarima_order 内部使用 SARIMAX 不含 exog 拟合。外生变量在 backtest 阶段启用。
        - 候选阶数已做三重截断保护：
          1. 候选值上限收紧至 {0,1,2}/{0,1}（非完整 p:0-3/d:0-2/q:0-3 笛卡尔积）
          2. (p+q+P+Q+d+D) > n//3 跳过
          3. 最多 50 组候选项
          理论上限 864 种组合，实际最多评估 ≤50 组，避免小样本 (history_window=18) 下 CV 不稳定。
        """
        n = len(endog)

        p_candidates = sorted({0, 1, min(2, max_p)})
        q_candidates = sorted({0, 1, min(2, max_q)})
        d_candidates = sorted({0, min(1, max_d)})
        P_candidates = sorted({0, min(1, max_P)})
        Q_candidates = sorted({0, min(1, max_Q)})
        D_candidates = sorted({0, min(1, max_D)})

        candidate_orders: list[tuple[tuple[int, int, int], tuple[int, int, int, int]]] = []
        for p in p_candidates:
            for d in d_candidates:
                for q in q_candidates:
                    for P in P_candidates:
                        for D in D_candidates:
                            for Q in Q_candidates:
                                if p == 0 and q == 0 and P == 0 and Q == 0:
                                    continue
                                if (p + q + P + Q + d + D) > n // 3:
                                    continue
                                candidate_orders.append(((p, d, q), (P, D, Q, s)))
                                if len(candidate_orders) >= 50:
                                    break
                            if len(candidate_orders) >= 50:
                                break
                        if len(candidate_orders) >= 50:
                            break
                    if len(candidate_orders) >= 50:
                        break
                if len(candidate_orders) >= 50:
                    break
            if len(candidate_orders) >= 50:
                break

        if not candidate_orders:
            return ((1, 0, 0), (0, 0, 0, s))

        return cv_select_sarima_order(endog, candidate_orders, fallback_order=((1, 0, 0), (0, 0, 0, s)))

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        # SARIMAX 在有足够历史数据时即可用，外生变量无则跳过
        min_train = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        return monthly_df[target_col].notna().sum() >= min_train

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        import warnings

        model_params = runtime_config.get("model_params", {}) or {}
        max_p = int(model_params.get("max_p", 2))
        max_d = int(model_params.get("max_d", 1))
        max_q = int(model_params.get("max_q", 2))
        max_P = int(model_params.get("max_P", 1))
        max_D = int(model_params.get("max_D", 1))
        max_Q = int(model_params.get("max_Q", 1))
        s = int(model_params.get("seasonal_period", 12))

        exog_cols = get_exog_columns(monthly_df, target_col, runtime_config)

        if exog_cols:
            df = monthly_df[["date", target_col] + exog_cols].copy()
            df[exog_cols] = df[exog_cols].ffill().bfill()
            exog_data = df[exog_cols].values
        else:
            df = monthly_df[["date", target_col]].copy()
            exog_data = None

        df = df.dropna(subset=[target_col]).copy()
        series = np.asarray(df[target_col].values, dtype=float).ravel()
        dates = df["date"].values

        # 自动定阶
        order, seasonal_order = self._auto_order(series, max_p, max_d, max_q, max_P, max_D, max_Q, s)
        (p, d, q) = order
        (P, D, Q, s) = seasonal_order

        min_train = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        min_train = max(min_train, s * 2 + p + q + P + Q)
        # 拟合起点：从 0 开始，覆盖整个训练集
        # 早期样本不足时由 try/except fallback 兜底（用 series[0] 占位）
        start_idx = 0

        preds: dict[Any, float] = {}
        for i in range(start_idx, len(series)):
            train_endog = series[:i]
            # 防御：空序列直接跳过，用 series[0] 作为预测值
            if len(train_endog) == 0:
                preds[dates[i]] = float(series[0]) if len(series) > 0 else 0.0
                continue
            train_exog = exog_data[:i] if exog_data is not None else None
            test_exog = exog_data[i : i + 1] if exog_data is not None else None
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    model = SARIMAX(
                        train_endog,
                        exog=train_exog,
                        order=(p, d, q),
                        seasonal_order=(P, D, Q, s),
                        enforce_stationarity=False,
                        enforce_invertibility=False,
                    )
                    fitted = model.fit(disp=False, maxiter=500)
                preds[dates[i]] = float(fitted.forecast(steps=1, exog=test_exog)[0])
            except Exception as e:
                logger.warning("Unexpected error in sarimax: %s", e)

                preds[dates[i]] = float(train_endog[-1]) if len(train_endog) > 0 else float(series[0])

        pred_series = pd.Series(preds, name="pred")
        actual = df.set_index("date")[target_col]
        residuals = actual - pred_series

        # 全量拟合获取最终预测
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                final_model = SARIMAX(
                    series,
                    exog=exog_data,
                    order=(p, d, q),
                    seasonal_order=(P, D, Q, s),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                final_fitted = final_model.fit(disp=False, maxiter=500)
            last_exog = exog_data[-1:] if exog_data is not None else None
            forecast = float(final_fitted.forecast(steps=1, exog=last_exog)[0])
        except Exception as e:
            logger.warning("Unexpected error in sarimax: %s", e)

            forecast = float(series[-1])

        diagnostics = {
            "order_p": p,
            "order_d": d,
            "order_q": q,
            "seasonal_P": P,
            "seasonal_D": D,
            "seasonal_Q": Q,
            "seasonal_s": s,
            "exog_columns": exog_cols,
            "model_family": "arima",
            "uses_autoregression": True,
            "order_selection_method": "rolling_ts_cv",
            "white_noise_pass": 0,
            "parameter_explanations": [
                {"name": "非季节性 (p,d,q)", "value": f"({p},{d},{q})", "meaning": "ARIMAX 非季节性阶数"},
                {"name": "季节性 (P,D,Q,s)", "value": f"({P},{D},{Q},{s})", "meaning": "SARIMAX 季节性阶数"},
                {
                    "name": "外生变量",
                    "value": ", ".join(exog_cols[:4]) if exog_cols else "无",
                    "meaning": "参与建模的外部特征列",
                },
            ],
        }

        lb_result = ljung_box_test(residuals)
        diagnostics.update(lb_result)
        if "final_fitted" in locals() and final_fitted is not None:
            try:
                diagnostics["coefficients"] = extract_arima_coefficients(final_fitted, exog_columns=exog_cols)
            except Exception as e:
                logger.warning("Unexpected error in sarimax: %s", e)

                pass
        diagnostics.setdefault("coefficients", [])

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
        P = int(model_result.diagnostics.get("seasonal_P", 0))
        D = int(model_result.diagnostics.get("seasonal_D", 0))
        Q = int(model_result.diagnostics.get("seasonal_Q", 0))
        s = int(model_result.diagnostics.get("seasonal_s", 12))
        exog_cols = model_result.diagnostics.get("exog_columns", [])

        series = np.array(values, dtype=float)

        # 获取最新外生变量行（预测期外生变量不可知，用最后一行的外生变量外推）
        # 已知限制：多步预测时外生变量始终不变，可能累积误差。
        # 改进方向：为外生变量建立独立预测模型，生成未来多步外生变量路径。
        exog_data = None
        if exog_cols and monthly_df is not None:
            exog_df = monthly_df[exog_cols].ffill().bfill()
            if len(exog_df) > 0:
                n_series = len(series)
                if len(exog_df) >= n_series:
                    exog_data = exog_df.values[:n_series]
                else:
                    pad_rows = n_series - len(exog_df)
                    exog_data = np.vstack([exog_df.values, np.repeat(exog_df.values[-1:], pad_rows, axis=0)])

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = SARIMAX(
                    series,
                    exog=exog_data,
                    order=(p, d, q),
                    seasonal_order=(P, D, Q, s),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                fitted = model.fit(disp=False, maxiter=500)
            next_exog = exog_data[-1:] if exog_data is not None else None
            return float(fitted.forecast(steps=1, exog=next_exog)[0])
        except Exception as e:
            logger.warning("Unexpected error in sarimax: %s", e)

            return float(series[-1])

    def forecast_direct(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        horizon: int,
    ) -> list[float]:
        """A 类：SARIMAX 一次性外推 horizon 步。仅用真实历史值 fit 一次。

        未来外生变量用最后一期已知值 repeat horizon 次。
        """
        import warnings

        p = int(model_result.diagnostics.get("order_p", 1))
        d = int(model_result.diagnostics.get("order_d", 0))
        q = int(model_result.diagnostics.get("order_q", 0))
        P = int(model_result.diagnostics.get("seasonal_P", 0))
        D = int(model_result.diagnostics.get("seasonal_D", 0))
        Q = int(model_result.diagnostics.get("seasonal_Q", 0))
        s = int(model_result.diagnostics.get("seasonal_s", 12))
        exog_cols = model_result.diagnostics.get("exog_columns", [])

        series = np.array(original_values, dtype=float)

        # 构建未来外生变量：最后一期 repeat horizon 次
        future_exog = None
        if exog_cols and monthly_df is not None:
            exog_df = monthly_df[exog_cols].ffill().bfill()
            if len(exog_df) > 0:
                last_exog_row = exog_df.values[-1:]
                future_exog = np.repeat(last_exog_row, horizon, axis=0)

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                # fit 只用真实历史值 + 对应的历史外生变量
                historical_exog = None
                if exog_cols and monthly_df is not None:
                    exog_df = monthly_df[exog_cols].ffill().bfill()
                    if len(exog_df) >= len(original_values):
                        historical_exog = exog_df.values[: len(original_values)]

                fitted_model = SARIMAX(
                    series,
                    exog=historical_exog,
                    order=(p, d, q),
                    seasonal_order=(P, D, Q, s),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                fitted = fitted_model.fit(disp=False, maxiter=500)
            forecasts = fitted.forecast(steps=horizon, exog=future_exog)
            return [float(v) for v in forecasts]
        except Exception as e:
            logger.warning("Unexpected error in sarimax: %s", e)

            return self._fallback_recursive(original_values, model_result, runtime_config, monthly_df, horizon)
