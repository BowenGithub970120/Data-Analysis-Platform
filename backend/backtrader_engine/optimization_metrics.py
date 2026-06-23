from __future__ import annotations

from typing import Any

OBJECTIVE_DIRECTIONS: dict[str, str] = {
    "sharpe_ratio": "max",
    "total_return": "max",
    "annual_return": "max",
    "win_rate": "max",
    "profit_loss_ratio": "max",
    "calmar_ratio": "max",
    "max_drawdown": "min",
}


def parse_metric_value(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace("%", "").replace(",", "").replace("¥", "").strip()
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def normalize_summary_metrics(summary: dict[str, Any] | None) -> dict[str, float | None]:
    summary = summary or {}
    total_return = parse_metric_value(summary.get("total_return"))
    annual_return = parse_metric_value(summary.get("annual_return"))
    max_drawdown = parse_metric_value(summary.get("max_drawdown"))
    sharpe_ratio = parse_metric_value(summary.get("sharpe_ratio"))
    win_rate = parse_metric_value(summary.get("win_rate"))
    profit_loss_ratio = parse_metric_value(summary.get("profit_loss_ratio"))

    if total_return is not None and abs(total_return) > 1:
        total_return /= 100
    if annual_return is not None and abs(annual_return) > 1:
        annual_return /= 100
    if max_drawdown is not None and abs(max_drawdown) > 1:
        max_drawdown /= 100
    if win_rate is not None and abs(win_rate) > 1:
        win_rate /= 100

    calmar_ratio = None
    if annual_return is not None and max_drawdown not in (None, 0):
        calmar_ratio = annual_return / abs(max_drawdown)

    return {
        "total_return": total_return,
        "annual_return": annual_return,
        "max_drawdown": max_drawdown,
        "sharpe_ratio": sharpe_ratio,
        "win_rate": win_rate,
        "profit_loss_ratio": profit_loss_ratio,
        "calmar_ratio": calmar_ratio,
    }


def extract_objective(metrics: dict[str, float | None], objective: str) -> float | None:
    return metrics.get(objective)


def sort_key(item: dict[str, Any], objective: str) -> float:
    value = item.get("objective")
    if value is None:
        return float("inf") if OBJECTIVE_DIRECTIONS.get(objective) == "min" else float("-inf")
    return float(value)


def should_reverse_sort(objective: str) -> bool:
    return OBJECTIVE_DIRECTIONS.get(objective, "max") != "min"
