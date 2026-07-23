"""异常检测模型：基于 STL 残差的统计异常识别，标记异常进出口波动。"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from ..constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from ..registry import BaseInsightModel
from ..stats import calc_mae, calc_mape, calc_rmse, ljung_box_test
from .diagnostics_coefficients import info_coefficients

logger = logging.getLogger(__name__)


class AnomalyDetectionModel(BaseInsightModel):
    model_key = "anomaly_detection"
    label = "异常检测"
    category = "diagnostics"
    description = "基于 STL 分解残差的异常值检测，适合识别异常进出口波动"
    uses_autoregression = False
    auto_register = False  # 不作为预测模型，仅用于诊断展示
    scenario_tags: list[str] = ["anomaly", "diagnostics", "outlier", "short_term"]
    preferred_sample_range: dict[str, int] = {"min": 12, "max": 200}
    recommended_for: list[str] = ["total_import", "beef_arrive", "beef_shipment"]

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        return {
            "groups": [
                {
                    "name": "检测参数",
                    "fields": [
                        {
                            "key": "anomaly_threshold",
                            "label": "异常阈值(σ)",
                            "component": "input-number",
                            "type": "number",
                            "default": 2.0,
                            "min": 1.0,
                            "max": 4.0,
                            "description": "残差超过N倍标准差视为异常",
                        },
                        {
                            "key": "seasonal_period",
                            "label": "季节周期",
                            "component": "input-number",
                            "type": "integer",
                            "default": 12,
                            "min": 2,
                            "max": 24,
                            "description": "STL 分解的季节周期",
                        },
                    ],
                }
            ]
        }

    def is_eligible(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> bool:
        min_train_size = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
        return monthly_df[target_col].notna().sum() >= max(min_train_size, 12)

    def _detect_anomalies(
        self, series: pd.Series, threshold: float, seasonal_period: int
    ) -> tuple[pd.Series, pd.Series, dict[str, Any]]:
        """基于 STL 残差的异常检测。返回 (anomaly_flags, residual, info)。"""
        from statsmodels.tsa.seasonal import STL

        try:
            stl = STL(series, period=seasonal_period, robust=True)
            result = stl.fit()
            residual = result.resid
        except Exception as _exc:
            # STL 失败时 fallback 到简单去趋势+去季节
            logger.exception("Suppressed error in anomaly_detection")
            trend = series.rolling(window=seasonal_period, center=True, min_periods=1).mean()
            detrended = series - trend
            seasonal = detrended.groupby(
                detrended.index.month if hasattr(detrended.index, "month") else range(len(detrended))
            ).transform("mean")
            residual = (detrended - seasonal).dropna()

        if residual.empty or residual.std() == 0:
            return pd.Series(False, index=series.index), residual, {"anomaly_count": 0}

        # Z-score 方法
        z_scores = (residual - residual.mean()) / residual.std()
        anomaly_flags = z_scores.abs() > threshold

        # IQR 方法（补充）
        q1, q3 = residual.quantile(0.25), residual.quantile(0.75)
        iqr = q3 - q1
        iqr_flags = (residual < q1 - 1.5 * iqr) | (residual > q3 + 1.5 * iqr)

        # 综合两种方法（取并集）
        combined = anomaly_flags | iqr_flags.reindex(anomaly_flags.index).fillna(False)

        info = {
            "anomaly_count": int(combined.sum()),
            "anomaly_ratio": float(combined.mean()),
            "z_score_max": float(z_scores.abs().max()),
            "iqr_lower": float(q1 - 1.5 * iqr),
            "iqr_upper": float(q3 + 1.5 * iqr),
            "residual_std": float(residual.std()),
            "method": "stl_residual_zscore_iqr",
        }

        # 标记异常点位置
        anomaly_dates = combined[combined].index.tolist()
        info["anomaly_dates"] = [str(d) for d in anomaly_dates[:10]]  # 最多10个

        return combined, residual, info

    def backtest(self, monthly_df: pd.DataFrame, target_col: str, runtime_config: dict[str, Any]) -> ModelResult:
        threshold = float(runtime_config.get("anomaly_threshold") or 2.0)
        seasonal_period = int(runtime_config.get("seasonal_period") or 12)

        raw = monthly_df[["date", target_col]].dropna().copy()
        if len(raw) < 12:
            last_value = float(raw[target_col].iloc[-1]) if not raw.empty else 0.0
            return ModelResult(
                model_name=self.label,
                forecast=last_value,
                backtest_mape=np.nan,
                backtest_mae=np.nan,
                backtest_rmse=np.nan,
                predictions=pd.Series(dtype=float),
                residuals=pd.Series(dtype=float),
                diagnostics={"model_family": "anomaly_detection", "skipped": True, "reason": "insufficient_data"},
                error_message="样本量不足，模型跳过训练",
                status="failed",
            )

        series = raw.set_index("date")[target_col].astype(float)

        # 异常检测
        anomaly_flags, residual, anomaly_info = self._detect_anomalies(series, threshold, seasonal_period)

        # 异常修正后的"清洁"序列用于预测
        cleaned = series.copy()
        cleaned[anomaly_flags] = np.nan
        cleaned = cleaned.interpolate(method="linear").bfill().ffill()

        # 简单预测：使用清洁序列的滚动均值
        window = min(seasonal_period, max(3, len(cleaned) // 3))
        forecast = float(cleaned.rolling(window=window, min_periods=1).mean().iloc[-1])

        # 回测：逐点使用历史滚动均值
        # 拟合起点：从 0 开始，让拟合线覆盖整个训练集
        # rolling 已经在内部用 min_periods=1 兜底
        start_idx = 0
        preds = {}
        for i in range(start_idx, len(raw)):
            hist = cleaned.iloc[: i + 1]
            if len(hist) < window:
                pred = float(hist.mean()) if len(hist) > 0 else 0.0
            else:
                pred = float(hist.rolling(window=window, min_periods=1).mean().iloc[-1])
            preds[raw["date"].iloc[i]] = pred

        pred_series = pd.Series(preds, name="pred")
        actual = raw.drop_duplicates(subset=["date"], keep="last").set_index("date")[target_col].astype(float)
        actual_aligned = actual.reindex(pred_series.index)
        residuals = actual_aligned - pred_series

        diagnostics = {
            "model_family": "anomaly_detection",
            "uses_autoregression": False,
            "anomaly_threshold_sigma": threshold,
            "seasonal_period": seasonal_period,
        }
        diagnostics.update(anomaly_info)
        diagnostics.update(ljung_box_test(residuals))
        diagnostics["coefficients"] = info_coefficients("异常检测 (无回归系数)", 0.0)

        return ModelResult(
            self.label,
            forecast,
            calc_mape(actual_aligned, pred_series),
            calc_mae(actual_aligned, pred_series),
            calc_rmse(actual_aligned, pred_series),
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
        """异常检测模型的预测 = 清洁序列滚动均值的延伸。"""
        seasonal_period = int(runtime_config.get("seasonal_period") or 12)
        threshold = float(runtime_config.get("anomaly_threshold") or 2.0)

        series = pd.Series(values)
        if len(series) < 3:
            return float(series.iloc[-1]) if len(series) > 0 else 0.0

        # 简单异常过滤
        mean_val = series.mean()
        std_val = series.std()
        if std_val > 0:
            z = (series - mean_val).abs() / std_val
            cleaned = series.copy()
            cleaned[z > threshold] = np.nan
            cleaned = cleaned.interpolate(method="linear").bfill().ffill()
        else:
            cleaned = series

        window = min(seasonal_period, max(3, len(cleaned) // 3))
        return float(cleaned.rolling(window=window, min_periods=1).mean().iloc[-1])
