"""Validate all library/*/config.yaml against strategy_config_schema.json.

Usage:
    python backend/src/apps/backtest/infrastructure/backtrader_engine/strategies/library/validate_configs.py

Exits with code 0 if all valid, 1 if any errors found.
Prints per-file validation results and a summary.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

_SCHEMA_PATH = Path(__file__).resolve().parent / "strategy_config_schema.json"
_LIB_DIR = Path(__file__).resolve().parent


# ─── Minimal JSON Schema validator (no external dependency) ─────────────


class ValidationError:
    def __init__(self, path: str, message: str):
        self.path = path
        self.message = message

    def __str__(self):
        return f"  {self.path}: {self.message}"


def _validate_type(value: Any, expected: Any, path: str, errors: list[ValidationError]) -> bool:
    """Validate value against a JSON Schema type spec."""
    if isinstance(expected, str):
        type_map = {
            "string": lambda v: isinstance(v, str),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
            "boolean": lambda v: isinstance(v, bool),
            "object": lambda v: isinstance(v, dict),
            "array": lambda v: isinstance(v, list),
        }
        if expected in type_map and not type_map[expected](value):
            # Allow int where number is expected
            if expected == "number" and isinstance(value, int) and not isinstance(value, bool):
                return True
            errors.append(ValidationError(path, f"expected {expected}, got {type(value).__name__} ({value!r})"))
            return False
    elif isinstance(expected, list):
        # JSON Schema "type": ["object", "null"] — check if any type matches
        if all(isinstance(t, str) for t in expected):
            # Pure type name list
            for t in expected:
                if _validate_type(value, t, path, []):
                    return True
            errors.append(ValidationError(path, f"expected one of {expected}, got {type(value).__name__}"))
            return False
        else:
            # "oneOf" with sub-schemas
            for opt in expected:
                sub_errors: list[ValidationError] = []
                _validate_schema(value, opt, path, sub_errors)
                if not sub_errors:
                    return True
            errors.append(ValidationError(path, f"does not match any of the allowed types"))
            return False
    return True


def _validate_schema(value: Any, schema: dict[str, Any], path: str, errors: list[ValidationError]) -> None:
    """Recursively validate value against a JSON Schema dict."""
    # type
    if "type" in schema:
        _validate_type(value, schema["type"], path, errors)

    # required (for objects)
    if isinstance(value, dict) and "required" in schema:
        for req_key in schema["required"]:
            if req_key not in value:
                errors.append(ValidationError(path, f"missing required property '{req_key}'"))

    # properties (for objects)
    if isinstance(value, dict) and "properties" in schema:
        for prop_name, prop_schema in schema["properties"].items():
            if prop_name in value:
                _validate_schema(value[prop_name], prop_schema, f"{path}.{prop_name}", errors)

    # enum
    if "enum" in schema and isinstance(value, (str, int, float, bool)):
        if value not in schema["enum"]:
            errors.append(ValidationError(path, f"value {value!r} not in enum {schema['enum']}"))

    # minimum
    if "minimum" in schema and isinstance(value, (int, float)):
        if value < schema["minimum"]:
            errors.append(ValidationError(path, f"value {value} < minimum {schema['minimum']}"))

    # maximum
    if "maximum" in schema and isinstance(value, (int, float)):
        if value > schema["maximum"]:
            errors.append(ValidationError(path, f"value {value} > maximum {schema['maximum']}"))

    # minLength
    if "minLength" in schema and isinstance(value, str):
        if len(value) < schema["minLength"]:
            errors.append(ValidationError(path, f"string length {len(value)} < minLength {schema['minLength']}"))

    # items (for arrays)
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            _validate_schema(item, schema["items"], f"{path}[{i}]", errors)

    # additionalProperties false
    if isinstance(value, dict) and schema.get("additionalProperties") is False:
        allowed = set(schema.get("properties", {}).keys())
        extra = set(value.keys()) - allowed
        if extra:
            errors.append(ValidationError(path, f"extra properties not allowed: {extra}"))

    # oneOf (top-level)
    if "oneOf" in schema:
        sub_errors_list: list[list[ValidationError]] = []
        for opt in schema["oneOf"]:
            sub_errs: list[ValidationError] = []
            _validate_schema(value, opt, path, sub_errs)
            sub_errors_list.append(sub_errs)
        if all(sub_errs for sub_errs in sub_errors_list):
            errors.append(ValidationError(path, "does not match any oneOf option"))


# ─── Simple YAML parser (same logic as library_loader.py) ────────────────


def _parse_simple_yaml(path: Path) -> dict[str, Any]:
    """Lightweight YAML parser — key: value and one-level nesting only."""
    if not path.exists():
        return {}
    result: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(0, result)]
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line_stripped = raw_line.split("#")[0].rstrip()
        if not line_stripped or ":" not in line_stripped:
            continue
        indent = len(line_stripped) - len(line_stripped.lstrip(" "))
        key_part, _, value_part = line_stripped.strip().partition(":")
        key_part = key_part.strip()
        value_part = value_part.strip().strip('"\'')
        while len(stack) > 1 and indent < stack[-1][0]:
            stack.pop()
        current = stack[-1][1]
        if not value_part:
            new_obj: dict[str, Any] = {}
            current[key_part] = new_obj
            stack.append((indent + 2, new_obj))
            continue
        normalized: Any = value_part
        if normalized.lower() in {"true", "false"}:
            normalized = normalized.lower() == "true"
        else:
            try:
                normalized = int(normalized)
            except ValueError:
                try:
                    normalized = float(normalized)
                except ValueError:
                    pass
        current[key_part] = normalized
    return result


# ─── Validate YAML list items (workaround for parser limitation) ─────────

_YAML_LIST_RE = re.compile(r"^\s+-\s+['\"]?([^'\"]+)['\"]?\s*$")


def _extract_list_field(text: str, field_name: str) -> list | None:
    """Extract list values from YAML text for a given field (e.g. 'symbols')."""
    lines = text.splitlines()
    in_list = False
    items = []
    for line in lines:
        stripped = line.strip()
        # Check for list items under the target field
        if stripped.startswith(f"{field_name}:"):
            in_list = True
            # Handle inline list: symbols: ["a", "b"]
            val = stripped.split(":", 1)[1].strip()
            if val.startswith("["):
                continue  # complex case, skip
            continue
        if in_list:
            m = _YAML_LIST_RE.match(line)
            if m:
                items.append(m.group(1))
            elif stripped and not stripped.startswith("-") and ":" in stripped:
                break  # next section
    return items if items else None


def _patch_yaml_lists(raw_text: str, parsed: dict[str, Any]) -> dict[str, Any]:
    """Fix list fields that the simple parser can't handle (e.g. symbols: [...])."""
    data = parsed.get("data", {})
    if not isinstance(data, dict):
        return parsed
    if "symbols" in data:
        val = data["symbols"]
        # Simple parser may capture YAML list items as empty dict (parser limitation)
        if isinstance(val, dict) and not val:
            symbols_list = _extract_list_field(raw_text, "symbols")
            if symbols_list:
                data["symbols"] = symbols_list
            else:
                # Keep as empty list to indicate "multi-symbol config exists but couldn't parse"
                data["symbols"] = []
        elif isinstance(val, str):
            symbols_list = _extract_list_field(raw_text, "symbols")
            if symbols_list:
                data["symbols"] = symbols_list
    return parsed


# ─── Main ────────────────────────────────────────────────────────────────


def main() -> None:
    schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))

    dirs = sorted(d for d in _LIB_DIR.iterdir() if d.is_dir())
    total = len(dirs)
    errors_all: list[tuple[str, list[ValidationError]]] = []
    warnings_all: list[tuple[str, str]] = []

    has_deprecated_ctp = 0
    has_deprecated_live = 0

    for d in dirs:
        config_path = d / "config.yaml"
        if not config_path.exists():
            warnings_all.append((d.name, "no config.yaml"))
            continue

        raw_text = config_path.read_text(encoding="utf-8")
        parsed = _parse_simple_yaml(config_path)
        parsed = _patch_yaml_lists(raw_text, parsed)

        errors: list[ValidationError] = []
        _validate_schema(parsed, schema, d.name, errors)

        if errors:
            errors_all.append((d.name, errors))

        # Track deprecated sections
        if "ctp" in parsed:
            has_deprecated_ctp += 1
        if "live" in parsed:
            has_deprecated_live += 1

    # ── Report ──
    valid = total - len(errors_all)
    print(f"\n{'='*60}")
    print(f"Strategy Config Validation Report")
    print(f"{'='*60}")
    print(f"  Total:    {total}")
    print(f"  Valid:    {valid}")
    print(f"  Invalid:  {len(errors_all)}")
    print(f"  Warnings: {len(warnings_all)}")
    if has_deprecated_ctp:
        print(f"  [DEPRECATED] ctp section:  {has_deprecated_ctp} files (should be removed)")
    if has_deprecated_live:
        print(f"  [DEPRECATED] live section: {has_deprecated_live} files (should be removed)")

    if errors_all:
        print(f"\n--- Errors ---")
        for name, errs in errors_all:
            print(f"\n[{name}]")
            for e in errs:
                print(e)

    if warnings_all:
        print(f"\n--- Warnings ---")
        for name, msg in warnings_all:
            print(f"  [{name}] {msg}")

    print()
    sys.exit(1 if errors_all else 0)


if __name__ == "__main__":
    main()
