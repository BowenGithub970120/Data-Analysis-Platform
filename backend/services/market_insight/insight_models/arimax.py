"""
ARIMAX 模型：带外生变量的自回归移动平均
使用 Rolling TS CV 自动选阶 + statsmodels SARIMAX（启用 exog）
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from backend.services.analysis_engine.cv_order import cv_select_arima_order

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import extract_arima_coefficients

logger = logging.getLogger(__name__)


class ArimaxModel(BaseInsightModel):
    model_key = "arimax"
    label = "ARIMAX"
    category = "arima"
    description = "ARIMAX(p,d,q) 带外生变量的自回归移动平均，利用外部特征辅助预测，自动 AIC 定阶"
    uses_autoregression = True
    requires_exogenous = "auto"
    auto_register = True
    scenario_tags: list[str] = ["exogenous", "short_term", "feature_rich", "autocorrelated"]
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
                            "label": "最大 AR 阶数 p",
                            "component": "input-number",
                            "default": 3,
                            "min": 0,
                            "max": 6,
                            "description": "自回归阶数上限",
                        },
                        {
                            "key": "max_d",
                            "label": "最大差分阶数 d",
                            "component": "input-number",
                            "default": 1,
                            "min": 0,
                            "max": 2,
                            "description": "差分阶数上限",
                        },
                        {
                            "key": "max_q",
                            "label": "最大 MA 阶数 q",
                            "component": "input-number",
                            "default": 3,
                            "min": 0,
                            "max": 6,
                            "description": "移动平均阶数上限",
                        },
                    ],
                }
            ]
        }

    def _get_exog_columns(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> list[str]:
        # other_countries 是小国合计，无对应的国别外生变量
        if target_col == "other_countries":
            return []
        selected = runtime_config.get("selected_feature_columns", [])
        if selected:
            return [c for c in selected if c in monthly_df.columns and c != target_col]

        skip_prefixes = ("date", "month", "year")
        # P1: 排除前瞻性预报列（含有未来月份信息，导致评估泄露）
        # 用 in 而非 endswith，因为 shipment_forecast_next_brazil 后缀是 _brazil
        skip_substrings = ("_forecast_next", "_forecast_phase_next")
        country_related: list[tuple[str, float]] = []
        other: list[tuple[str, float]] = []
        # 从 target_col 提取国别关键词
        country_keywords = {target_col.lower()}
        _ALIAS_MAP: dict[str, list[str]] = {
            "new_zealand": ["new_zealand", "new zealand"],
            "usa": ["usa", "united_states", "united states"],
        }
        for alias in _ALIAS_MAP.get(target_col.lower(), []):
            country_keywords.add(alias)
        for col in monthly_df.columns:
            if col == target_col:
                continue
            if any(str(col).lower().startswith(p) for p in skip_prefixes):
                continue
            if any(s in str(col).lower() for s in skip_substrings):
                continue
            if not pd.api.types.is_numeric_dtype(monthly_df[col]):
                continue
            coverage = monthly_df[col].notna().mean()
            if coverage < 0.5:
                continue
            col_lower = str(col).lower()
            is_related = any(kw in col_lower for kw in country_keywords)
            entry = (str(col), coverage)
            if is_related:
                country_related.append(entry)
            else:
                other.append(entry)
        # 按覆盖率降序排列：国别相关优先，不够再补其他
        country_related.sort(key=lambda x: -x[1])
        other.sort(key=lambda x: -x[1])
        # 不设上限：使用全部国别相关列，不够再补其他列
        result = [c for c, _ in country_related]
        # 保底：如果没有任何国别相关列（如 other_countries），回退到最多6个
        if not result:
            result = [c for c, _ in other[:6]]
        return result

    def _auto_order(
        self,
        endog: np.ndarray,
        exog: np.ndarray | None,
        max_p: int,
        max_d: int,
        max_q: int,
    ) -> tuple:
        """
        Rolling TS CV 选阶：生成候选阶数，用 cv_select_arima_order 选最优。

        注意：因 cv_select_arima_order 内部使用 ARIMA（非 SARIMAX），
        外生变量不直接参与选阶，但在 backtest 中拟合 SARIMAX 时启用 exog。
        """
        n = len(endog)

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

        return cv_select_arima_order(endog, candidate_orders, fallback_order=(1, 0, 0))

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        exog_cols = self._get_exog_columns(monthly_df, target_col, runtime_config)
        return len(exog_cols) > 0

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        import warnings

        model_params = runtime_config.get("model_params", {}) or {}
        max_p = int(model_params.get("max_p", 3))
        max_d = int(model_params.get("max_d", 1))
        max_q = int(model_params.get("max_q", 3))

        exog_cols = self._get_exog_columns(monthly_df, target_col, runtime_config)

        df = monthly_df[["date", target_col] + exog_cols].copy()
        df = df.dropna(subset=[target_col]).copy()
        # 对外生变量缺失值前向填充
        df[exog_cols] = df[exog_cols].ffill().bfill()

        series = df[target_col].values
        exog_data = df[exog_cols].values
        dates = df["date"].values

        # 自动定阶
        order = self._auto_order(series, exog_data, max_p, max_d, max_q)
        p, d, q = order

        min_train = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        seasonal_period = int(runtime_config.get("seasonal_period") or DEFAULT_RUNTIME_CONFIG["seasonal_period"])
        # 拟合起点：从 0 开始，覆盖整个训练集
        # 早期样本不足时由 try/except fallback 兜底（用 series[0] 占位）
        start_idx = 0

        preds: dict[Any, float] = {}
        for i in range(start_idx, len(series)):
            train_endog = series[:i]
            train_exog = exog_data[:i]
            test_exog = exog_data[i : i + 1]
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    model = SARIMAX(
                        train_endog,
                        exog=train_exog,
                        order=(p, d, q),
                        enforce_stationarity=False,
                        enforce_invertibility=False,
                    )
                    fitted = model.fit(disp=False, maxiter=500)
                preds[dates[i]] = float(fitted.forecast(steps=1, exog=test_exog)[0])
            except Exception as e:
                logger.exception("Unexpected error in arimax")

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
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                final_fitted = final_model.fit(disp=False, maxiter=500)
            # 外推：使用最后一行的外生变量
            last_exog = exog_data[-1:].copy()
            forecast = float(final_fitted.forecast(steps=1, exog=last_exog)[0])
        except Exception as e:
            logger.exception("Unexpected error in arimax")

            forecast = float(series[-1])

        diagnostics = {
            "order_p": p,
            "order_d": d,
            "order_q": q,
            "exog_columns": exog_cols,
            "model_family": "arima",
            "uses_autoregression": True,
            "order_selection_method": "rolling_ts_cv",
            "white_noise_pass": 0,
            "parameter_explanations": [
                {"name": "(p,d,q)", "value": f"({p},{d},{q})", "meaning": "ARIMAX 非季节性阶数"},
                {"name": "外生变量", "value": ", ".join(exog_cols[:5]), "meaning": "参与建模的外部特征列"},
            ],
        }

        lb_result = ljung_box_test(residuals)
        diagnostics.update(lb_result)
        # final_fitted 可能在 try/except 中未成功赋值（外生变量缺失等），做存在性判断
        if "final_fitted" in locals() and final_fitted is not None:
            try:
                diagnostics["coefficients"] = extract_arima_coefficients(final_fitted, exog_columns=exog_cols)
            except Exception as e:
                logger.exception("Unexpected error in arimax")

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
        exog_cols = model_result.diagnostics.get("exog_columns", [])

        series = np.array(values, dtype=float)

        # 获取最新外生变量行
        # 已知限制：多步预测时外生变量始终不变，可能累积误差。
        # 改进方向：为外生变量建立独立预测模型，生成未来多步外生变量路径。
        exog_data = None
        if exog_cols and monthly_df is not None:
            exog_df = monthly_df[exog_cols].ffill().bfill()
            if len(exog_df) > 0:
                # 历史外生变量对齐 series 长度
                n_series = len(series)
                if len(exog_df) >= n_series:
                    exog_data = exog_df.values[:n_series]
                else:
                    # 外生变量行数不够时，用最后一期重复填充到 series 长度
                    pad_rows = n_series - len(exog_df)
                    exog_data = np.vstack([exog_df.values, np.repeat(exog_df.values[-1:], pad_rows, axis=0)])

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = SARIMAX(
                    series,
                    exog=exog_data,  # 用最新外生变量行做外推预测
                    order=(p, d, q),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                fitted = model.fit(disp=False, maxiter=500)
            next_exog = exog_data[-1:] if exog_data is not None else None
            return float(fitted.forecast(steps=1, exog=next_exog)[0])
        except Exception as e:
            logger.exception("Unexpected error in arimax")

            return float(series[-1])

    def forecast_direct(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        horizon: int,
    ) -> list[float]:
        """A 类：ARIMAX 一次性外推 horizon 步。仅用真实历史值 fit 一次。

        未来外生变量用最后一期已知值 repeat horizon 次。
        """
        import warnings

        p = int(model_result.diagnostics.get("order_p", 1))
        d = int(model_result.diagnostics.get("order_d", 0))
        q = int(model_result.diagnostics.get("order_q", 0))
        exog_cols = model_result.diagnostics.get("exog_columns", [])

        series = np.array(original_values, dtype=float)

        # 构建未来外生变量：最后一期 repeat horizon 次
        future_exog = None
        historical_exog = None
        if exog_cols and monthly_df is not None:
            exog_df = monthly_df[exog_cols].ffill().bfill()
            if len(exog_df) > 0:
                last_exog_row = exog_df.values[-1:]
                future_exog = np.repeat(last_exog_row, horizon, axis=0)
                # 历史外生变量对齐 original_values 长度
                if len(exog_df) >= len(original_values):
                    historical_exog = exog_df.values[: len(original_values)]

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fitted_model = SARIMAX(
                    series,
                    exog=historical_exog,
                    order=(p, d, q),
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                fitted = fitted_model.fit(disp=False, maxiter=500)
            forecasts = fitted.forecast(steps=horizon, exog=future_exog)
            return [float(v) for v in forecasts]
        except Exception as e:
            logger.exception("Unexpected error in arimax")

            return self._fallback_recursive(original_values, model_result, runtime_config, monthly_df, horizon)
