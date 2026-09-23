from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def _to_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace("%", "").replace(",", "")
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def build_default_constraints(param_grid: dict[str, list[Any]]) -> list[dict[str, Any]]:
    constraints: list[dict[str, Any]] = []
    if "fast_period" in param_grid and "slow_period" in param_grid:
        constraints.append({"type": "lt", "left": "fast_period", "right": "slow_period"})
    if "entry_period" in param_grid and "exit_period" in param_grid:
        constraints.append({"type": "gt", "left": "entry_period", "right": "exit_period"})
    return constraints


def evaluate_constraint(params: dict[str, Any], constraint: dict[str, Any]) -> bool:
    ctype = str(constraint.get("type") or "").strip().lower()
    left_key = str(constraint.get("left") or "").strip()
    right_key = str(constraint.get("right") or "").strip()
    left = params.get(left_key)
    right = params.get(right_key)

    if ctype in {"lt", "lte", "gt", "gte"}:
        left_num = _to_number(left)
        right_num = _to_number(right)
        if left_num is None or right_num is None:
            return True
        if ctype == "lt":
            return left_num < right_num
        if ctype == "lte":
            return left_num <= right_num
        if ctype == "gt":
            return left_num > right_num
        return left_num >= right_num

    if ctype == "requires":
        trigger_key = str(constraint.get("if") or "").strip()
        trigger_value = constraint.get("equals", True)
        required_key = str(constraint.get("requires") or "").strip()
        if params.get(trigger_key) == trigger_value:
            required = params.get(required_key)
            return required not in (None, "", [])
        return True

    return True


def filter_combinations(
    combinations: Iterable[dict[str, Any]],
    constraints: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    accepted: list[dict[str, Any]] = []
    filtered = 0
    for combo in combinations:
        if all(evaluate_constraint(combo, constraint) for constraint in constraints):
            accepted.append(combo)
        else:
            filtered += 1
    return accepted, filtered
