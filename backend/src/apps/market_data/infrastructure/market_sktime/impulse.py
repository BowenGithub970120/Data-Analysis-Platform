"""
market_sktime/impulse.py - 脉冲响应分析服务
===========================================
提供脉冲分析、场景冲击应用等功能。
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from backend.src.apps.market_data.infrastructure.market_sktime.forecast import SktimeForecastService

logger = logging.getLogger(__name__)


class SktimeImpulseService:
    """脉冲响应分析服务"""

    def __init__(self, forecast_service: SktimeForecastService) -> None:
        self._forecast = forecast_service

    def impulse_analysis(
        self,
        model_id: str,
        horizon: int,
        shock_name: str,
        shock_type: str,
        shock_value: float,
        shock_field: str | None = None,
        shock_strategy: str = "all",
        shock_periods: list[int] | None = None,
        future_exogenous: list[dict[str, Any]] | None = None,
        request_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """执行脉冲分析"""
        baseline = self._forecast.predict(model_id, horizon, future_exogenous, request_context)
        baseline_points = baseline["prediction_points"]
        shock_rows = self._apply_impulse_to_exogenous(
            future_exogenous,
            horizon,
            shock_type,
            shock_value,
            shock_field,
            shock_strategy,
            shock_periods or [],
        )
        shocked = self._forecast.predict(model_id, horizon, shock_rows, request_context)
        shocked_points = shocked["prediction_points"]
        impulse_id = str(uuid.uuid4())
        points: list[dict[str, Any]] = []
        deltas: list[float] = []
        for index, base_point in enumerate(baseline_points):
            shocked_point = shocked_points[index]
            delta = float(shocked_point["value"]) - float(base_point["value"])
            deltas.append(delta)
            points.append(
                {
                    "step": index + 1,
                    "timestamp": base_point["timestamp"],
                    "baseline": float(base_point["value"]),
                    "shocked": float(shocked_point["value"]),
                    "delta": delta,
                }
            )
        result = {
            "impulse_id": impulse_id,
            "model_id": model_id,
            "horizon": horizon,
            "shock_name": shock_name,
            "shock_type": shock_type,
            "shock_value": shock_value,
            "shock_field": shock_field,
            "shock_strategy": shock_strategy,
            "shock_periods": shock_periods or [],
            "summary": {
                "max_delta": max(deltas) if deltas else 0.0,
                "min_delta": min(deltas) if deltas else 0.0,
                "cumulative_delta": float(sum(deltas)),
            },
            "points": points,
        }
        return result

    def _apply_impulse_to_exogenous(
        self,
        rows: list[dict[str, Any]] | None,
        horizon: int,
        shock_type: str,
        shock_value: float,
        shock_field: str | None,
        shock_strategy: str,
        shock_periods: list[int],
    ) -> list[dict[str, Any]]:
        """应用脉冲到外生变量"""
        base_rows = rows or [{"step": step + 1, "impulse_base": 0.0} for step in range(horizon)]
        adjusted_rows: list[dict[str, Any]] = []
        active_steps = self._resolve_impulse_steps(horizon, shock_strategy, shock_periods)
        for row_index, raw in enumerate(base_rows[:horizon], start=1):
            row = dict(raw)
            numeric_keys = [key for key, value in row.items() if key != "timestamp" and isinstance(value, int | float)]
            target_key = (
                shock_field if shock_field in numeric_keys else (numeric_keys[0] if numeric_keys else "impulse_base")
            )
            base_value = float(row.get(target_key, 0.0) or 0.0)
            if row_index in active_steps:
                if shock_type == "level":
                    row[target_key] = base_value + shock_value
                else:
                    row[target_key] = base_value * (1 + shock_value)
            adjusted_rows.append(row)
        return adjusted_rows

    def _resolve_impulse_steps(self, horizon: int, shock_strategy: str, shock_periods: list[int]) -> set[int]:
        """解析脉冲步长"""
        if shock_strategy == "first":
            return {1}
        if shock_strategy == "front_n":
            upper = max(1, min(horizon, shock_periods[0] if shock_periods else 3))
            return set(range(1, upper + 1))
        if shock_strategy == "custom":
            return {step for step in shock_periods if 1 <= step <= horizon}
        return set(range(1, horizon + 1))
