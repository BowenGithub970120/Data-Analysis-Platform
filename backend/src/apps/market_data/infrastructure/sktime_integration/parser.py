from __future__ import annotations

from typing import Any


class ParamSchemaParser:
    def parse(self, schema: dict[str, Any], raw_params: dict[str, Any] | None) -> dict[str, Any]:
        values = raw_params or {}
        normalized: dict[str, Any] = {}
        for group in schema.get("groups", []):
            for field in group.get("fields", []):
                key = field["key"]
                value = values.get(key, field.get("default"))
                normalized[key] = self._coerce_value(field, value)
        return normalized

    def build_defaults(self, schema: dict[str, Any]) -> dict[str, Any]:
        defaults: dict[str, Any] = {}
        for group in schema.get("groups", []):
            for field in group.get("fields", []):
                defaults[field["key"]] = field.get("default")
        return defaults

    def _coerce_value(self, field: dict[str, Any], value: Any) -> Any:
        field_type = field.get("type")
        if value is None:
            return None
        if field_type == "integer":
            number = int(value)
            self._validate_range(field, number)
            return number
        if field_type == "number":
            number = float(value)
            self._validate_range(field, number)
            return number
        if field_type == "boolean":
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                return value.lower() in {"1", "true", "yes", "on"}
            return bool(value)
        if field_type == "enum":
            options = [item["value"] for item in field.get("options", [])]
            if options and value not in options:
                raise ValueError(f"参数 {field['key']} 不在允许范围内")
            return value
        if field_type == "array":
            if not isinstance(value, list):
                raise ValueError(f"参数 {field['key']} 必须为数组")
            return value
        return value

    def _validate_range(self, field: dict[str, Any], value: float) -> None:
        min_value = field.get("min")
        max_value = field.get("max")
        if min_value is not None and value < min_value:
            raise ValueError(f"参数 {field['key']} 不能小于 {min_value}")
        if max_value is not None and value > max_value:
            raise ValueError(f"参数 {field['key']} 不能大于 {max_value}")
