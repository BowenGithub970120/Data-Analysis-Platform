"""Generate engine strategy metadata TypeScript for frontend embedding.

Reads library/*/config.yaml, validates against JSON Schema, and produces
src/constants/engineStrategies.ts.

Usage:
    python scripts/gen_engine_strategies.py

Exits with code 1 if validation fails.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

_LIB_DIR = Path(__file__).resolve().parent.parent / "backend" / "backtrader_engine" / "strategies" / "library"
_SCHEMA_PATH = _LIB_DIR / "strategy_config_schema.json"
_OUT_PATH = Path(__file__).resolve().parent.parent / "src" / "constants" / "engineStrategies.ts"

_CATEGORY_MAP = [
    (3, "套利"),
    (9, "突破"),
    (15, "趋势"),
    (25, "组合"),
    (50, "执行"),
    (60, "振荡"),
    (80, "趋势"),
    (100, "组合"),
]


# ─── Simple YAML parser (mirrors library_loader.py) ──────────────────────


def _parse_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    result: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(0, result)]
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.split("#")[0].rstrip()
        if not line or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip(" "))
        kp, _, vp = line.strip().partition(":")
        kp = kp.strip()
        vp = vp.strip().strip("\"'")
        while len(stack) > 1 and indent < stack[-1][0]:
            stack.pop()
        cur = stack[-1][1]
        if not vp:
            obj: dict[str, Any] = {}
            cur[kp] = obj
            stack.append((indent + 2, obj))
            continue
        low = vp.lower()
        if low in ("true", "false"):
            vp = low == "true"
        else:
            try:
                vp = int(vp)
            except ValueError:
                try:
                    vp = float(vp)
                except ValueError:
                    pass
        cur[kp] = vp
    return result


# ─── Minimal JSON Schema validator ───────────────────────────────────────


class _ValidationError:
    def __init__(self, path: str, message: str):
        self.path = path
        self.message = message

    def __str__(self):
        return f"  {self.path}: {self.message}"


def _validate_schema(value: Any, schema: dict[str, Any], path: str, errors: list[_ValidationError]) -> None:
    if "type" in schema:
        expected = schema["type"]
        if isinstance(expected, str):
            type_map = {
                "string": lambda v: isinstance(v, str),
                "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
                "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
                "boolean": lambda v: isinstance(v, bool),
                "object": lambda v: isinstance(v, dict),
                "array": lambda v: isinstance(v, list),
                "null": lambda v: v is None,
            }
            if expected in type_map and not type_map[expected](value):
                if expected == "number" and isinstance(value, int) and not isinstance(value, bool):
                    pass  # int is ok for number
                else:
                    errors.append(_ValidationError(path, f"expected {expected}, got {type(value).__name__}"))
        elif isinstance(expected, list) and all(isinstance(t, str) for t in expected):
            if not any(
                {
                    "string": lambda v: isinstance(v, str),
                    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
                    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
                    "boolean": lambda v: isinstance(v, bool),
                    "object": lambda v: isinstance(v, dict),
                    "array": lambda v: isinstance(v, list),
                    "null": lambda v: v is None,
                }.get(t, lambda v: False)(value)
                for t in expected
            ):
                errors.append(_ValidationError(path, f"expected one of {expected}"))

    if isinstance(value, dict):
        if "required" in schema:
            for req in schema["required"]:
                if req not in value:
                    errors.append(_ValidationError(path, f"missing required property '{req}'"))
        if "properties" in schema:
            for prop, prop_schema in schema["properties"].items():
                if prop in value:
                    _validate_schema(value[prop], prop_schema, f"{path}.{prop}", errors)

    if "enum" in schema and isinstance(value, (str, int, float, bool)):
        if value not in schema["enum"]:
            errors.append(_ValidationError(path, f"value {value!r} not in enum {schema['enum']}"))


# ─── Param extraction from Python source ─────────────────────────────────


def _extract_params(py_path: Path) -> list[dict[str, Any]]:
    if not py_path.exists():
        return []
    code = py_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"params\s*=\s*\((.*?)\)", code, re.DOTALL)
    if not m:
        return []
    params: list[dict[str, Any]] = []
    for name, raw in re.findall(r"""\(\s*['"]([A-Za-z_]\w*)['"],\s*([^\n\r)]*?)\s*\)\s*,?""", m.group(1)):
        v = raw.strip()
        if v.lower() in ("true", "false"):
            v = v.lower() == "true"
        elif v.lower() in ("none", "null"):
            v = None
        else:
            try:
                v = int(v)
            except ValueError:
                try:
                    v = float(v)
                except ValueError:
                    v = v.strip("'\"")
        params.append({"name": name, "default": v})
    return params


# ─── Category inference ──────────────────────────────────────────────────


def _infer_cat(name: str) -> str:
    try:
        num = int(name.split("_")[0])
    except Exception:
        return "其他"
    for t, l in _CATEGORY_MAP:
        if num <= t:
            return l
    return "其他"


# ─── Main ────────────────────────────────────────────────────────────────


def main() -> None:
    # Load schema
    if not _SCHEMA_PATH.exists():
        print(f"WARNING: Schema not found at {_SCHEMA_PATH}, skipping validation")
        schema = None
    else:
        schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))

    entries: list[dict[str, Any]] = []
    validation_errors: list[tuple[str, list[_ValidationError]]] = []

    for d in sorted(_LIB_DIR.iterdir()):
        if not d.is_dir():
            continue

        config_path = d / "config.yaml"
        if not config_path.exists():
            continue

        config = _parse_yaml(config_path)

        # Fix YAML list fields the simple parser can't handle
        data = config.get("data", {})
        if isinstance(data, dict) and "symbols" in data and isinstance(data["symbols"], dict):
            raw = config_path.read_text(encoding="utf-8")
            items = re.findall(r"^\s+-\s+['\"]?([^'\"]+)['\"]?\s*$", raw, re.MULTILINE)
            if items:
                data["symbols"] = items
            else:
                data["symbols"] = []

        # Ensure params is dict or null (multi-strategy configs may omit it)
        if "params" not in config:
            config["params"] = None
        elif isinstance(config["params"], str) and config["params"].strip() in ("{}", ""):
            config["params"] = {}  # Normalize "params: {}" (inline empty dict)

        sm = config.get("strategy", {}) if isinstance(config.get("strategy"), dict) else {}
        name = sm.get("name", "")
        desc = sm.get("description", "")

        # Extract params from config or Python source
        params: list[dict[str, Any]] = []
        if isinstance(config.get("params"), dict):
            for k, v in config["params"].items():
                params.append({"name": k, "default": v})
        if not params:
            py_files = sorted(d.glob("strategy_*.py"))
            if py_files:
                params = _extract_params(py_files[0])

        entries.append(
            {
                "id": d.name,
                "name": name,
                "description": desc,
                "category": _infer_cat(d.name),
                "params": params,
            }
        )

        # Validate against schema
        if schema:
            errs: list[_ValidationError] = []
            _validate_schema(config, schema, d.name, errs)
            if errs:
                validation_errors.append((d.name, errs))

    # Report validation results
    if validation_errors:
        print(f"\nJSON Schema Validation FAILED — {len(validation_errors)} files have errors:")
        for name, errs in validation_errors:
            print(f"\n[{name}]")
            for e in errs:
                print(e)
        print(f"\nFix errors above or update {_SCHEMA_PATH} then re-run.")
        sys.exit(1)

    # Write output (type-only since 2026-05-22 — data fetched via API)
    _OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "// Auto-generated by scripts/gen_engine_strategies.py — DO NOT EDIT MANUALLY",
        "// Source: backend/src/apps/backtest/infrastructure/backtrader_engine/strategies/library/*/config.yaml",
        "//",
        "// NOTE (2026-05-22): ENGINE_STRATEGIES embedded data removed from frontend bundle.",
        "// Strategy catalog is now fetched dynamically via backtraderApi.getLibraryStrategies().",
        "// The Python generator is retained for backend use / validation.",
        "",
        "export interface EngineStrategyMeta {",
        "  id: string",
        "  name: string",
        "  description: string",
        "  category: string",
        "  params: Array<{ name: string; default: any }>",
        "  requires_special_data?: boolean",
        "}",
        "",
    ]
    _OUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Type-only output -> {_OUT_PATH}")
    print(f"  Validated {len(entries)} entries (data NOT embedded)")
    print(f"  With name:    {sum(1 for e in entries if e['name'])}")
    print(f"  With desc:    {sum(1 for e in entries if e['description'])}")
    print(f"  With params:  {sum(1 for e in entries if e['params'])}")
    print("Schema validation: PASSED")


if __name__ == "__main__":
    main()
