from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ParamSchema:
    name: str
    type: str
    default: Any
    min: float | None = None
    max: float | None = None


class ParamValidationError(ValueError):
    pass


_TYPE_ALIASES = {
    "int": "integer",
    "integer": "integer",
    "float": "number",
    "number": "number",
    "bool": "boolean",
    "boolean": "boolean",
    "str": "text",
    "text": "text",
}


def _normalize_type(param_type: str) -> str:
    return _TYPE_ALIASES.get(str(param_type).strip().lower(), "text")


def _coerce_boolean(value: Any, name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        if value in (0, 1):
            return bool(value)
        raise ParamValidationError(f"参数 '{name}' 必须是布尔值")
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "y", "on"}:
            return True
        if normalized in {"false", "0", "no", "n", "off"}:
            return False
    raise ParamValidationError(f"参数 '{name}' 必须是布尔值")


def _coerce_value(value: Any, schema: ParamSchema) -> Any:
    normalized_type = _normalize_type(schema.type)
    try:
        if normalized_type == "integer":
            if isinstance(value, bool):
                raise ParamValidationError(f"参数 '{schema.name}' 必须是整数")
            if isinstance(value, str) and not value.strip():
                value = schema.default
            numeric = float(value)
            if not numeric.is_integer():
                raise ParamValidationError(f"参数 '{schema.name}' 必须是整数")
            return int(numeric)
        if normalized_type == "number":
            if isinstance(value, bool):
                raise ParamValidationError(f"参数 '{schema.name}' 必须是数值")
            if isinstance(value, str) and not value.strip():
                value = schema.default
            return float(value)
        if normalized_type == "boolean":
            return _coerce_boolean(value, schema.name)
        return value if value is not None else schema.default
    except ParamValidationError:
        raise
    except (TypeError, ValueError) as exc:
        raise ParamValidationError(f"参数 '{schema.name}' 类型不匹配，期望 {_normalize_type(schema.type)}") from exc


def _validate_range(value: Any, schema: ParamSchema) -> None:
    normalized_type = _normalize_type(schema.type)
    if normalized_type not in {"integer", "number"}:
        return
    if schema.min is not None and value < schema.min:
        raise ParamValidationError(f"参数 '{schema.name}' 不能小于 {schema.min}")
    if schema.max is not None and value > schema.max:
        raise ParamValidationError(f"参数 '{schema.name}' 不能大于 {schema.max}")


def validate_and_coerce(params: dict[str, Any], schema: Iterable[ParamSchema]) -> dict[str, Any]:
    validated = dict(params)
    for item in schema:
        raw_value = validated.get(item.name, item.default)
        coerced = _coerce_value(raw_value, item)
        _validate_range(coerced, item)
        validated[item.name] = coerced
    return validated


def validate_param_dependencies(strategy_id: str, params: dict[str, Any]) -> None:
    if strategy_id in {"MACross", "RUMI"}:
        fast_period = params.get("fast_period")
        slow_period = params.get("slow_period")
        if fast_period is not None and slow_period is not None and fast_period >= slow_period:
            raise ParamValidationError("参数依赖校验失败：fast_period 必须小于 slow_period")

    if strategy_id == "RSI":
        oversold = params.get("oversold")
        overbought = params.get("overbought")
        if oversold is not None and overbought is not None and oversold >= overbought:
            raise ParamValidationError("参数依赖校验失败：oversold 必须小于 overbought")

    if strategy_id == "Grid":
        lower_price = params.get("lower_price")
        upper_price = params.get("upper_price")
        if lower_price and upper_price and lower_price >= upper_price:
            raise ParamValidationError("参数依赖校验失败：lower_price 必须小于 upper_price")
