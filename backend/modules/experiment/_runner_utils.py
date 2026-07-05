"""
Experiment runner 共享工具函数
==============================
提取自 runner.py，供 ExperimentRunnerService 复用。
"""

from __future__ import annotations

import json
import logging
import random
from collections.abc import Callable
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


def parse_llm_params(content: str, parameter_space: dict[str, Any]) -> dict[str, Any]:
    """Parse LLM response content into a parameter dict.

    Attempts JSON extraction. Falls back to empty dict on parse failure.
    Validates that parsed keys exist in the parameter space (if space is non-empty).
    """
    text = content.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [line for line in lines if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()

    try:
        parsed: dict[str, Any] = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start:end])
            except json.JSONDecodeError:
                logger.warning("Failed to parse LLM params from response: %s", text[:200])
                return {}
        else:
            logger.warning("No JSON object found in LLM response: %s", text[:200])
            return {}

    if not isinstance(parsed, dict):
        logger.warning("LLM params is not a dict: %s", type(parsed))
        return {}

    if parameter_space:
        valid_keys = set(parameter_space.keys())
        filtered: dict[str, Any] = {}
        for key, value in parsed.items():
            root_key = key.split(".")[0]
            if root_key in valid_keys or not valid_keys:
                filtered[key] = value
        return filtered

    return parsed


def random_fallback_params(parameter_space: dict[str, Any]) -> dict[str, Any]:
    """Generate random parameter values when LLM is unavailable.

    For each parameter in the space, picks a random value from the allowed range/list.
    Supports space formats: {"param": [v1, v2, ...]} and {"param": {"min": X, "max": Y}}.
    """
    if not parameter_space:
        return {}

    result: dict[str, Any] = {}
    for key, spec in parameter_space.items():
        if isinstance(spec, list) and spec:
            result[key] = random.choice(spec)
        elif isinstance(spec, dict):
            min_val = spec.get("min")
            max_val = spec.get("max")
            step = spec.get("step")
            if min_val is not None and max_val is not None:
                if isinstance(min_val, int) and isinstance(max_val, int):
                    result[key] = random.randint(min_val, max_val)
                else:
                    value = random.uniform(float(min_val), float(max_val))
                    if step is not None:
                        step_f = float(step)
                        value = round(value / step_f) * step_f
                    result[key] = round(value, 6)
            elif isinstance(spec, list) and spec:
                result[key] = random.choice(spec)
        elif spec is not None and not isinstance(spec, (list, dict)):
            result[key] = spec
    return result


def parse_dates(base: dict[str, Any]) -> tuple[datetime, datetime]:
    """Extract start_date / end_date from payload base dict."""
    start_date = datetime.strptime(str(base.get("startDate")), "%Y-%m-%d")
    end_date = datetime.strptime(str(base.get("endDate")), "%Y-%m-%d").replace(hour=23, minute=59, second=59)
    return start_date, end_date


def compute_oos_window(
    start_date: datetime,
    end_date: datetime,
    train_ratio: float = 0.7,
    min_total_days: int = 30,
    min_oos_days: int = 7,
) -> dict[str, datetime] | None:
    """Compute out-of-sample validation window."""
    from datetime import timedelta as _td

    if not start_date or not end_date or end_date <= start_date:
        return None
    total_seconds = (end_date - start_date).total_seconds()
    total_days = total_seconds / 86400.0
    if total_days < min_total_days:
        return None
    train_seconds = total_seconds * float(train_ratio)
    train_end = start_date + _td(seconds=train_seconds)
    oos_start = train_end
    oos_days = (end_date - oos_start).total_seconds() / 86400.0
    if oos_days < min_oos_days:
        return None
    return {
        "train_start": start_date,
        "train_end": train_end,
        "oos_start": oos_start,
        "oos_end": end_date,
    }


def slim_result(result: dict[str, Any]) -> dict[str, Any]:
    """Trim backtest result to essential fields."""
    if not result:
        return {}
    return {
        "totalReturn": result.get("totalReturn"),
        "annualReturn": result.get("annualReturn"),
        "maxDrawdown": result.get("maxDrawdown"),
        "sharpeRatio": result.get("sharpeRatio"),
        "profitFactor": result.get("profitFactor"),
        "winRate": result.get("winRate"),
        "totalTrades": result.get("totalTrades"),
    }


def build_generator_hints(regime: dict[str, Any]) -> dict[str, Any]:
    """Build strategy generator hints from regime data."""
    families = regime.get("strategyFamilies") or []
    return {
        "preferredFamilies": families[:3],
        "regime": regime.get("regime"),
        "promptHint": (
            f"Focus on {', '.join(families[:2]) or 'robust'} setups under "
            f"{regime.get('label') or 'current'} conditions with risk controls."
        ),
    }


def build_best_output(best: dict[str, Any] | None) -> dict[str, Any] | None:
    """Build best strategy output from ranked result."""
    if not best:
        return None
    result = best.get("result") or {}
    oos_result = best.get("oosResult") or {}
    oos_summary = None
    if oos_result:
        oos_summary = {
            "totalReturn": oos_result.get("totalReturn"),
            "maxDrawdown": oos_result.get("maxDrawdown"),
            "sharpeRatio": oos_result.get("sharpeRatio"),
            "totalTrades": oos_result.get("totalTrades"),
        }
    return {
        "name": best.get("name"),
        "score": best.get("score"),
        "source": best.get("source"),
        "overrides": best.get("overrides"),
        "snapshot": best.get("snapshot"),
        "summary": {
            "totalReturn": result.get("totalReturn"),
            "maxDrawdown": result.get("maxDrawdown"),
            "sharpeRatio": result.get("sharpeRatio"),
            "totalTrades": result.get("totalTrades"),
        },
        "oosSummary": oos_summary,
        "oosScore": best.get("oosScore"),
        "oosDegradation": best.get("oosDegradation"),
        "oosOverfit": bool(best.get("oosOverfit")),
    }


def emit_event(callback: Callable | None, event: str, data: dict[str, Any]) -> None:
    """Safely invoke a progress callback."""
    import contextlib

    if callback:
        with contextlib.suppress(Exception):
            callback({"event": event, **data})


def extract_indicator_params(code: str) -> list:
    """Extract indicator parameter definitions from strategy code.

    Minimal implementation — returns empty list.
    Full implementation deferred to when LLM pipeline is added.
    """
    return []
