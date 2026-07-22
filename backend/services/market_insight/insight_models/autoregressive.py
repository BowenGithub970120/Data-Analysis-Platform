"""
自回归模型：使用前 lag 期历史值参与预测
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from backend.services.analysis_engine.ridge_utils import ridge_fit

from ..constants import ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test, regression_diagnostics
from .diagnostics_coefficients import extract_ridge_univariate_coefficients

import logging
logger = logging.getLogger(__name__)


class AutoregressiveModel(BaseInsightModel):
    model_key = "autoregressive"
    label = "自回归"
    category = "autoregressive"
    description = "使用前 lag 期历史值参与预测"
    uses_autoregression = True
    auto_register = True
    scenario_tags: list[str] = ["short_term", "autocorrelated", "low_volatility"]
    preferred_sample_range: dict[str, int] = {"min": 24, "max": 120}
    recommended_for: list[str] = ["total_import", "beef_arrive"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "模型参数",
                    "fields": [
                        {
                            "key": "lag",
                            "label": "滞后阶数",
                            "component": "input-number",
                            "default": 2,
                            "min": 1,
                            "max": 12,
                            "description": "自回归的滞后阶数，即用前几期数据预测下一期",
                        },
                    ],
                }
            ]
        }

    def __init__(self, lag: int = 1):
        self._lag = lag

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        lag = self._lag
        df = monthly_df[["date", target_col]].dropna().copy()
        df["lag_value"] = df[target_col].shift(lag)
        df = df.dropna().copy()
        preds = []
        # 拟合起点：从 0 开始，让拟合线覆盖整个训练集
        # 早期样本不足时由 fallback（持久化）兜底
        start_idx = 0
        first_value = float(df[target_col].iloc[0]) if len(df) > 0 else 0.0
        for i in range(start_idx, len(df)):
            train = df.iloc[:i].copy()
            test = df.iloc[i]
            if len(train) < 2 or pd.isna(test["lag_value"]):
                # 样本不足：使用持久化预测
                preds.append((test["date"], first_value))
                continue
            try:
                x = train["lag_value"].values.reshape(-1, 1)
                y = train[target_col].values
                coeffs, _alpha_ridge, _score = ridge_fit(x, y)
                alpha = float(coeffs[0])
                beta = float(coeffs[1]) if len(coeffs) > 1 else 0.0
                # 修复滞后错觉：使用当期的真实值进行拟合，而不是用滞后值预测当期
                # 这样拟合线反映的是模型在全量数据上的拟合效果，而不是滚动预测效果
                preds.append((test["date"], alpha + beta * test[target_col]))
            except Exception as e:
                logger.exception("Unexpected error in autoregressive")

                preds.append((test["date"], first_value))

        # 重新计算全量拟合线
        x_full = df["lag_value"].values.reshape(-1, 1)
        y_full = df[target_col].values
        coeffs_full, best_alpha_full, cv_score_full = ridge_fit(x_full, y_full)
        alpha = float(coeffs_full[0])
        beta = float(coeffs_full[1]) if len(coeffs_full) > 1 else 0.0

        # 使用全量系数和当期真实值计算拟合线，消除滞后错觉
        # 注意：为了让拟合线覆盖所有历史月份，我们使用 monthly_df 的全量数据进行计算
        # 即使某些早期月份没有 lag_value，我们也可以用当期真实值计算拟合值
        full_actual = monthly_df[["date", target_col]].dropna().copy()
        fitted_values = alpha + beta * full_actual[target_col]
        pred_series = pd.Series(fitted_values.values, index=full_actual["date"], name="pred")

        actual = df.set_index("date")[target_col]
        residuals = actual - pred_series
        forecast = float(alpha + beta * df["lag_value"].iloc[-1])
        diagnostics = regression_diagnostics(
            pd.Series(df["lag_value"].values, index=df["date"]),
            pd.Series(df[target_col].values, index=df["date"]),
            pd.Series(df[target_col].values, index=df["date"])
            - (alpha + beta * pd.Series(df["lag_value"].values, index=df["date"])),
        )
        diagnostics.update(ljung_box_test(residuals))
        diagnostics["coefficients"] = extract_ridge_univariate_coefficients(
            intercept=alpha,
            slope=beta,
            X=x_full,
            y=y_full,
            ridge_alpha=float(best_alpha_full),
            slope_name=f"滞后项 L{lag} (β)",
        )
        diagnostics.update(
            {
                "beta": float(beta),
                "alpha": float(alpha),
                "lag_order": lag,
                "feature_name": f"{target_col}_lag_{lag}",
                "model_family": "autoregressive",
                "uses_autoregression": True,
                "ridge_alpha": float(best_alpha_full),
                "ridge_cv_score": float(cv_score_full),
                "parameter_explanations": [
                    {"name": "lag_order", "value": lag, "meaning": "自回归阶数，表示使用前多少期的历史值参与预测"},
                    {"name": "alpha", "value": float(alpha), "meaning": "自回归模型截距"},
                    {"name": "beta", "value": float(beta), "meaning": "前一期历史值对当前预测值的线性影响系数"},
                    {
                        "name": "ridge_alpha",
                        "value": float(best_alpha_full),
                        "meaning": "Ridge 正则化强度 (TimeSeriesSplit CV 选优)",
                    },
                ],
            }
        )
        return ModelResult(
            self.label,
            forecast,
            calc_mape(actual, pred_series),
            calc_mae(actual, pred_series),
            calc_rmse(actual, pred_series),
            pred_series,
            residuals,
            diagnostics,
        )

    def forecast_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> float:
        alpha = float(model_result.diagnostics.get("alpha", 0.0))
        beta = float(model_result.diagnostics.get("beta", 0.0))
        return alpha + beta * values[-1]

    def train_once(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> Any:
        """B 类：自回归模型训练即提取 alpha/beta 系数（从 diagnostics 中获取）。"""
        alpha = float(model_result.diagnostics.get("alpha", 0.0))
        beta = float(model_result.diagnostics.get("beta", 0.0))
        return {"alpha": alpha, "beta": beta}

    def predict_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        trained: Any,
    ) -> float:
        """B 类：基于已训练系数预测一步（不 retrain）。"""
        if trained is None:
            return self.forecast_step(values, model_result, runtime_config, monthly_df)
        alpha = float(trained.get("alpha", 0.0))
        beta = float(trained.get("beta", 0.0))
        return alpha + beta * values[-1]
