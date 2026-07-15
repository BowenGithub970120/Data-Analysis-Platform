"""
SktimeBridgeModel — 桥接 Sktime 的高级时序模型到 Insight 页面

通过 runtime_config 中的 sktime_model 参数切换底层 Sktime 模型，
让 Insight 页面可以直接使用 ETS / Theta / Holt-Winters / ARIMA / SARIMA 等模型的能力。

可用模型由 sktime_integration.registry 动态发现，当前稳定可用：
  ets          - ETS 自适应指数平滑
  theta        - Theta 方法（M3 竞赛冠军方案）
  holt_winters - Holt-Winters 三重指数平滑
  arima        - ARIMA 自回归移动平均（需 pmdarima）
  sarima       - SARIMA 季节性 ARIMA（需 pmdarima）
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import extract_arima_coefficients, info_coefficients

logger = logging.getLogger(__name__)

# 当前在无 pmdarima/prophet 环境下实际可用的 Sktime 模型列表
_AVAILABLE_SKTIME_MODELS: list[dict[str, str]] = [
    {"label": "ETS（自适应指数平滑）", "value": "ets"},
    {"label": "Theta（M3竞赛方法）", "value": "theta"},
    {"label": "Holt-Winters（三重指数平滑）", "value": "holt_winters"},
    {"label": "ARIMA（自回归移动平均）", "value": "arima"},
    {"label": "SARIMA（季节性ARIMA）", "value": "sarima"},
]
_AVAILABLE_KEYS = {m["value"] for m in _AVAILABLE_SKTIME_MODELS}


class SktimeBridgeModel(BaseInsightModel):
    model_key = "sktime_bridge"
    label = "Sktime桥接"
    category = "bridge"
    description = "桥接 Sktime 的 ETS / Theta / Holt-Winters / ARIMA / SARIMA 等高级时序模型，支持季节性建模与趋势分解"
    uses_autoregression = True
    auto_register = True
    lifecycle = "stable"
    scenario_tags: list[str] = ["advanced", "seasonal", "trend", "monthly", "quarterly", "arima"]
    preferred_sample_range: dict[str, int] = {"min": 24, "max": 200}
    recommended_for: list[str] = ["total_import", "beef_arrive", "beef_shipment"]
    quick_start_params: dict[str, Any] = {"sktime_model": "ets"}

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "Sktime 模型选择",
                    "fields": [
                        {
                            "key": "sktime_model",
                            "label": "底层模型",
                            "component": "select",
                            "default": "ets",
                            "options": _AVAILABLE_SKTIME_MODELS,
                            "description": "选择要桥接的 Sktime 模型",
                        },
                    ],
                },
                {
                    "name": "Holt-Winters 参数",
                    "fields": [
                        {
                            "key": "hw_trend",
                            "label": "趋势类型",
                            "component": "select",
                            "default": "add",
                            "options": [
                                {"label": "加法趋势", "value": "add"},
                                {"label": "乘法趋势", "value": "mul"},
                                {"label": "无趋势", "value": ""},
                            ],
                            "description": "Holt-Winters 趋势分量类型",
                        },
                        {
                            "key": "hw_seasonal",
                            "label": "季节性类型",
                            "component": "select",
                            "default": "add",
                            "options": [
                                {"label": "加法季节性", "value": "add"},
                                {"label": "乘法季节性", "value": "mul"},
                                {"label": "无季节性", "value": ""},
                            ],
                            "description": "Holt-Winters 季节性分量类型",
                        },
                        {
                            "key": "hw_sp",
                            "label": "季节周期",
                            "component": "input-number",
                            "default": 12,
                            "min": 1,
                            "max": 24,
                            "step": 1,
                            "description": "季节性周期（月度数据通常为 12）",
                        },
                    ],
                },
                {
                    "name": "ARIMA / SARIMA 参数",
                    "fields": [
                        {
                            "key": "arima_seasonal",
                            "label": "季节性",
                            "component": "switch",
                            "default": False,
                            "description": "是否启用季节性（SARIMA）",
                        },
                        {
                            "key": "arima_sp",
                            "label": "季节周期",
                            "component": "input-number",
                            "default": 12,
                            "min": 1,
                            "max": 24,
                            "step": 1,
                            "description": "SARIMA 季节性周期（月度数据通常为 12）",
                        },
                    ],
                },
            ]
        }

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        min_train_size = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        return monthly_df[target_col].notna().sum() >= max(min_train_size, 24)

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        sktime_model = str(runtime_config.get("sktime_model", "ets"))
        if sktime_model not in _AVAILABLE_KEYS:
            logger.warning("未知 sktime_model=%s，回退到 ets", sktime_model)
            sktime_model = "ets"

        # Sktime 桥接：用 get_fitted_values 取 in-sample 拟合值，覆盖整个训练集区间
        # （不再依赖 backtest_horizon，区间由 history_window 控制；早期 NaN 由 bfill/ffill 兜底）
        series = monthly_df[["date", target_col]].dropna().copy()
        actual = pd.Series(series[target_col].values, dtype=float)

        artifacts, fitted_aligned = _fit_and_get_fitted(actual, sktime_model, runtime_config)

        forecast = float(_predict_one(artifacts, sktime_model))
        residuals = actual - fitted_aligned

        diagnostics = ljung_box_test(residuals.dropna())
        diagnostics.update(
            {
                "white_noise_pass": (
                    float(abs(residuals.dropna().autocorr(lag=1)) < 0.3) if len(residuals.dropna()) > 2 else np.nan
                ),
                "model_family": "bridge",
                "uses_autoregression": True,
                "sktime_model": sktime_model,
                "parameter_explanations": [
                    {
                        "name": "sktime_model",
                        "value": sktime_model,
                        "meaning": f"底层使用的 Sktime 模型: {sktime_model}",
                    },
                ],
            }
        )
        # 尝试提取 ARIMA/SARIMA 类的闭式系数；其他模型退化为 info 占位
        sktime_coefs: list[dict[str, Any]] = []
        forecaster = getattr(artifacts, "forecaster", None)
        if forecaster is not None and sktime_model in ("arima", "sarima"):
            try:
                sktime_coefs = extract_arima_coefficients(forecaster)
            except Exception:
                sktime_coefs = []
        if not sktime_coefs:
            sktime_coefs = info_coefficients(f"Sktime {sktime_model} 模型", 0.0)
        diagnostics["coefficients"] = sktime_coefs

        return ModelResult(
            self.label,
            forecast,
            calc_mape(actual, fitted_aligned),
            calc_mae(actual, fitted_aligned),
            calc_rmse(actual, fitted_aligned),
            fitted_aligned,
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
        sktime_model = str(runtime_config.get("sktime_model", "ets"))
        if sktime_model not in _AVAILABLE_KEYS:
            sktime_model = "ets"

        y = pd.Series(values, dtype=float)
        artifacts, _ = _fit_and_get_fitted(y, sktime_model, runtime_config)
        return float(_predict_one(artifacts, sktime_model))

    def forecast_direct(
        self,
        original_values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        horizon: int,
    ) -> list[float]:
        """A 类：Sktime 桥接一次性外推 horizon 步。仅用真实历史值 fit 一次。"""
        from backend.services.sktime_integration.registry import sktime_registry

        sktime_model = str(runtime_config.get("sktime_model", "ets"))
        if sktime_model not in _AVAILABLE_KEYS:
            sktime_model = "ets"

        y = pd.Series(original_values, dtype=float)
        params = _build_model_params(sktime_model, runtime_config)
        model = sktime_registry.build(sktime_model)
        try:
            artifacts = model.fit(y, fh=list(range(1, horizon + 1)), params=params if params else None)
            pred_series = model.predict(artifacts, fh=list(range(1, horizon + 1)))
            return [float(v) for v in pred_series.values]
        except Exception:
            return self._fallback_recursive(
                original_values, model_result, runtime_config, monthly_df, horizon
            )


# ── 内部工具 ──────────────────────────────────────────────────────────────────


def _build_model_params(sktime_model: str, runtime_config: dict[str, Any]) -> dict[str, Any]:
    """根据模型类型构造参数字典，传给 BaseSktimeModel.fit()。"""
    if sktime_model == "holt_winters":
        trend = runtime_config.get("hw_trend", "add") or None
        seasonal = runtime_config.get("hw_seasonal", "add") or None
        sp = max(1, int(runtime_config.get("hw_sp", 12) or 12))
        return {"trend": trend, "seasonal": seasonal, "sp": sp}
    if sktime_model in ("arima", "sarima"):
        arima_seasonal = bool(runtime_config.get("arima_seasonal", sktime_model == "sarima"))
        arima_sp = max(1, int(runtime_config.get("arima_sp", 12) or 12))
        return {"seasonal": arima_seasonal, "sp": arima_sp}
    return {}


def _fit_and_get_fitted(y: pd.Series, sktime_model: str, runtime_config: dict[str, Any]) -> tuple[Any, pd.Series]:
    """Fit sktime model and return (artifacts, fitted_values_aligned_to_y)."""
    from backend.services.sktime_integration.registry import sktime_registry

    model = sktime_registry.build(sktime_model)
    params = _build_model_params(sktime_model, runtime_config)
    artifacts = model.fit(y, fh=[1], params=params if params else None)
    fitted = model.get_fitted_values(artifacts, y)
    # reindex to y.index to guarantee alignment
    fitted_aligned = fitted.reindex(y.index).bfill().ffill()
    return artifacts, fitted_aligned


def _predict_one(artifacts: Any, sktime_model: str) -> float:
    """Predict 1-step ahead using the sktime model artifacts."""
    from backend.services.sktime_integration.registry import sktime_registry

    model = sktime_registry.build(sktime_model)
    return float(model.predict(artifacts, fh=[1]).iloc[0])
