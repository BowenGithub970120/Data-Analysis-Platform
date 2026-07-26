"""
market_sktime/backtest.py - 回测服务
=========================================
提供滚动回测、稳定性评分等功能。
"""

from __future__ import annotations

import logging
import math
from typing import Any

import pandas as pd

from backend.src.apps.market_data.infrastructure.market_sktime.forecast import SktimeForecastService

logger = logging.getLogger(__name__)


class SktimeBacktestService:
    """回测服务"""

    def __init__(self, forecast_service: SktimeForecastService) -> None:
        self._forecast = forecast_service

    def build_backtest_windows(
        self,
        *,
        timestamps: list[str],
        values: list[float],
        frequency: str,
        model_key: str,
        hyperparams: dict[str, Any] | None,
        exogenous: list[dict[str, Any]] | None,
        mode: str,
        horizon: int,
        window_size: int,
        step_size: int,
        max_windows: int,
    ) -> list[dict[str, Any]]:
        """构建回测窗口"""
        total_size = len(values)
        rows: list[dict[str, Any]] = []
        if total_size <= window_size + horizon:
            return rows
        for end in range(window_size, total_size - horizon + 1, max(1, step_size)):
            start = 0 if mode == "expanding" else max(0, end - window_size)
            train_timestamps = timestamps[start:end]
            train_values = values[start:end]
            actual_values = [float(item) for item in values[end : end + horizon]]
            actual = float(actual_values[0]) if actual_values else None
            try:
                train_result = self._forecast.train_model(
                    dataset_name="backtest",
                    series_name="backtest",
                    timestamps=train_timestamps,
                    values=train_values,
                    model_name=model_key,
                    frequency=frequency,
                    forecast_horizon=horizon,
                    hyperparams=hyperparams,
                    exogenous=exogenous[start:end] if exogenous else None,
                )
                predict_result = self._forecast.predict(
                    train_result["model_id"],
                    horizon,
                    future_exogenous=exogenous[end : end + horizon] if exogenous else None,
                )
                forecast_values = [
                    float(item["value"])
                    for item in predict_result["prediction_points"][:horizon]
                    if item.get("value") is not None
                ]
            except Exception as _exc:
                logger.exception("Suppressed error in backtest")
                forecast_values = []
            forecast = float(forecast_values[0]) if forecast_values else None
            if actual is None or forecast is None:
                continue
            abs_error = abs(actual - forecast)
            ape = abs_error / abs(actual) * 100 if actual else None
            horizon_metrics = []
            squared_errors = []
            apes = []
            abs_errors = []
            for step_index in range(horizon):
                actual_step = actual_values[step_index] if step_index < len(actual_values) else None
                forecast_step = forecast_values[step_index] if step_index < len(forecast_values) else None
                if actual_step is not None and forecast_step is not None:
                    step_abs_error = abs(actual_step - forecast_step)
                    step_ape = step_abs_error / abs(actual_step) * 100 if actual_step else None
                    squared_errors.append(step_abs_error * step_abs_error)
                    abs_errors.append(step_abs_error)
                    if step_ape is not None:
                        apes.append(step_ape)
                else:
                    step_abs_error = None
                    step_ape = None
                horizon_metrics.append(
                    {
                        "step": step_index + 1,
                        "actual": actual_step,
                        "forecast": forecast_step,
                        "abs_error": step_abs_error,
                        "ape": step_ape,
                    }
                )
            aggregate = {
                "mae": float(sum(abs_errors) / len(abs_errors)) if abs_errors else None,
                "mape": float(sum(apes) / len(apes)) if apes else None,
                "rmse": float(math.sqrt(sum(squared_errors) / len(squared_errors))) if squared_errors else None,
            }
            rows.append(
                {
                    "index": len(rows) + 1,
                    "train_size": len(train_values),
                    "actual": actual,
                    "forecast": forecast,
                    "abs_error": abs_error,
                    "ape": ape,
                    "horizon_metrics": horizon_metrics,
                    "aggregate": aggregate,
                }
            )
        return rows[-max_windows:]

    def build_backtest_summary(
        self,
        *,
        timestamps: list[str],
        values: list[float],
        frequency: str,
        forecast_horizon: int,
        multi_model_results: list[dict[str, Any]],
        backtest_config: dict[str, Any] | None,
        request_context: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """构建回测摘要"""
        config = backtest_config or {}
        enabled = bool(config.get("enabled", True))
        window_mode = str(config.get("window_mode") or "expanding")
        horizon_mode = str(config.get("horizon_mode") or "multi")
        step_size = max(1, int(config.get("step_size") or 1))
        max_windows = max(3, int(config.get("max_windows") or 12))
        raw_window_size = config.get("window_size")
        numeric_values = [float(value) for value in values]
        sample_size = len(numeric_values)

        if not enabled:
            return {
                "enabled": False,
                "window_mode": window_mode,
                "horizon_mode": horizon_mode,
                "window_size": raw_window_size,
                "step_size": step_size,
                "max_windows": max_windows,
                "window_count": 0,
                "summary": "本轮已关闭滚动回测，仅输出训练与预测结果。",
                "stability_score": None,
                "windows": [],
                "sliding_windows": [],
                "compare_models": [],
                "warnings": [],
                "horizon_metrics": [],
                "sliding_horizon_metrics": [],
            }

        if sample_size < 18:
            return {
                "enabled": True,
                "window_mode": window_mode,
                "horizon_mode": horizon_mode,
                "window_size": raw_window_size,
                "step_size": step_size,
                "max_windows": max_windows,
                "window_count": 0,
                "summary": "样本不足，暂不建议解读滚动回测稳定性。",
                "stability_score": None,
                "windows": [],
                "sliding_windows": [],
                "compare_models": [],
                "warnings": ["样本长度少于 18，真实滚动回测稳定性有限。"],
                "horizon_metrics": [],
                "sliding_horizon_metrics": [],
            }

        horizon = 1 if horizon_mode == "single" else max(1, min(3, forecast_horizon))
        auto_window_size = max(8, min(sample_size - horizon, max(horizon * 3, sample_size // 2)))
        base_window = max(horizon + 2, min(sample_size - horizon, int(raw_window_size or auto_window_size)))
        compare_models: list[dict[str, Any]] = []
        primary_expanding: list[dict[str, Any]] = []
        primary_sliding: list[dict[str, Any]] = []

        for index, item in enumerate(multi_model_results[:4]):
            train = item.get("train") or {}
            model_key = item.get("model_key") or train.get("model_name")
            hyperparams = train.get("normalized_params") or train.get("best_params") or {}
            supports_exogenous = (
                bool(item.get("supports_exogenous")) if item.get("supports_exogenous") is not None else False
            )
            train_payload = (train.get("supabase_row") or {}).get("training_payload") or {}
            exogenous_data = train_payload.get("exogenous") if supports_exogenous else None
            expanding_windows = self.build_backtest_windows(
                timestamps=timestamps,
                values=numeric_values,
                frequency=frequency,
                model_key=model_key,
                hyperparams=hyperparams,
                exogenous=exogenous_data,
                mode="expanding",
                horizon=horizon,
                window_size=base_window,
                step_size=step_size,
                max_windows=max_windows,
            )
            sliding_windows = self.build_backtest_windows(
                timestamps=timestamps,
                values=numeric_values,
                frequency=frequency,
                model_key=model_key,
                hyperparams=hyperparams,
                exogenous=exogenous_data,
                mode="sliding",
                horizon=horizon,
                window_size=base_window,
                step_size=step_size,
                max_windows=max_windows,
            )
            primary_windows = sliding_windows if window_mode == "sliding" and sliding_windows else expanding_windows
            stability_score, mean_ape, _ = self._score_backtest_windows(primary_windows)
            mae_values = [
                w["aggregate"]["mae"] for w in primary_windows if w.get("aggregate", {}).get("mae") is not None
            ]
            mape_values = [
                w["aggregate"]["mape"] for w in primary_windows if w.get("aggregate", {}).get("mape") is not None
            ]
            rmse_values = [
                w["aggregate"]["rmse"] for w in primary_windows if w.get("aggregate", {}).get("rmse") is not None
            ]
            compare_models.append(
                {
                    "model_key": item.get("model_key"),
                    "model_label": item.get("model_label"),
                    "metric_key": "mape",
                    "metric_value": mean_ape,
                    "stability_score": stability_score,
                    "source_window_mode": window_mode,
                    "aggregate": {
                        "mae": float(sum(mae_values) / len(mae_values)) if mae_values else None,
                        "mape": float(sum(mape_values) / len(mape_values)) if mape_values else None,
                        "rmse": float(sum(rmse_values) / len(rmse_values)) if rmse_values else None,
                    },
                }
            )
            if index == 0:
                primary_expanding = expanding_windows
                primary_sliding = sliding_windows

        primary_windows = primary_sliding if window_mode == "sliding" and primary_sliding else primary_expanding
        stability_score, mean_ape, volatility = self._score_backtest_windows(primary_windows)
        warnings: list[str] = []
        if stability_score is not None and stability_score < 70:
            warnings.append("真实滚动回测显示误差波动较大，建议重新评估主模型。")
        if mean_ape is not None and mean_ape >= 15:
            warnings.append("滚动回测平均 APE 偏高，业务解释应保守。")
        if volatility is not None and volatility >= 8:
            warnings.append("不同窗口误差离散度较高，模型可能对市场阶段较敏感。")

        best_window = min(primary_windows, key=lambda item: item["abs_error"]) if primary_windows else None
        worst_window = max(primary_windows, key=lambda item: item["abs_error"]) if primary_windows else None
        return {
            "enabled": True,
            "window_mode": window_mode,
            "horizon_mode": horizon_mode,
            "window_size": base_window,
            "step_size": step_size,
            "max_windows": max_windows,
            "window_count": len(primary_windows),
            "summary": "已基于真实滚动训练生成回测结果。"
            if primary_windows
            else "回测窗口不足，暂无法形成稳定性结论。",
            "stability_score": stability_score,
            "warnings": warnings,
            "best_window": best_window,
            "worst_window": worst_window,
            "windows": primary_expanding,
            "sliding_windows": primary_sliding,
            "compare_models": compare_models,
            "horizon_metrics": self._aggregate_horizon_metrics(primary_expanding, horizon),
            "sliding_horizon_metrics": self._aggregate_horizon_metrics(primary_sliding, horizon),
        }

    def _score_backtest_windows(self, windows: list[dict[str, Any]]) -> tuple[float | None, float | None, float | None]:
        """评分回测窗口"""
        apes = [window["ape"] for window in windows if window.get("ape") is not None]
        if not apes:
            return None, None, None
        mean_ape = float(sum(apes) / len(apes))
        volatility = float(pd.Series(apes).std(ddof=0)) if len(apes) > 1 else 0.0
        stability_score = max(0.0, 100 - mean_ape - volatility)
        return stability_score, mean_ape, volatility

    def _aggregate_horizon_metrics(self, windows: list[dict[str, Any]], horizon: int) -> list[dict[str, Any]]:
        """聚合时域指标"""
        rows: list[dict[str, Any]] = []
        for step in range(1, horizon + 1):
            step_items = []
            for window in windows:
                horizon_metrics = window.get("horizon_metrics") or []
                matched = next((item for item in horizon_metrics if item.get("step") == step), None)
                if matched:
                    step_items.append(matched)
            abs_errors = [float(item["abs_error"]) for item in step_items if item.get("abs_error") is not None]
            apes = [float(item["ape"]) for item in step_items if item.get("ape") is not None]
            squared_errors = [error * error for error in abs_errors]
            rows.append(
                {
                    "step": step,
                    "mae": float(sum(abs_errors) / len(abs_errors)) if abs_errors else None,
                    "mape": float(sum(apes) / len(apes)) if apes else None,
                    "rmse": float(math.sqrt(sum(squared_errors) / len(squared_errors))) if squared_errors else None,
                }
            )
        return rows

    def resolve_recommended_row(
        self,
        leaderboard: list[dict[str, Any]],
        backtest: dict[str, Any],
    ) -> dict[str, Any] | None:
        """解析推荐行"""
        compare_models = {
            item.get("model_key"): item for item in backtest.get("compare_models") or [] if item.get("model_key")
        }
        if compare_models:
            ranked = []
            for row in leaderboard:
                model_key = row.get("model_key")
                compare_row = compare_models.get(model_key, {})
                aggregate = compare_row.get("aggregate") or {}
                ranked.append(
                    (
                        aggregate.get("mape")
                        if aggregate.get("mape") is not None
                        else row.get("metrics", {}).get("mape")
                        if row.get("metrics")
                        else float("inf"),
                        -(compare_row.get("stability_score") or 0.0),
                        row,
                    )
                )
            ranked.sort(key=lambda item: (item[0] if item[0] is not None else float("inf"), item[1]))
            return ranked[0][2] if ranked else None
        return leaderboard[0] if leaderboard else None

    def build_recommendation_reason(
        self, recommended_row: dict[str, Any] | None, backtest: dict[str, Any]
    ) -> str | None:
        """构建推荐原因"""
        if not recommended_row:
            return None
        compare_row = next(
            (
                item
                for item in backtest.get("compare_models") or []
                if item.get("model_key") == recommended_row.get("model_key")
            ),
            None,
        )
        aggregate = (compare_row or {}).get("aggregate") or {}
        if aggregate.get("mape") is not None and compare_row and compare_row.get("stability_score") is not None:
            return f"滚动回测 MAPE {aggregate.get('mape'):.2f}% ，稳定性 {compare_row.get('stability_score'):.2f}，综合表现最佳。"
        metric = (recommended_row.get("metrics") or {}).get("mape")
        if metric is not None:
            return f"排行榜 MAPE {float(metric):.2f}% ，当前作为推荐主模型。"
        return "当前模型在本轮分析中综合表现最佳。"
