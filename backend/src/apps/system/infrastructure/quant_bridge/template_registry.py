"""
quant_bridge.template_registry
================================
构建策略迁移清单（bridge/library API 的数据来源）。

数据来源：项目内 backend/src/apps/backtest/infrastructure/backtrader_engine/strategies/library/ 目录，
直接读取各子目录下的 config.yaml + strategy_*.py + README.md。

不再依赖 backtrader_web 源项目的绝对路径，可在任何环境运行。
"""

from __future__ import annotations

import contextlib
import re
from pathlib import Path
from typing import Any


# library/ 在项目内的位置（向上查找到含 src/apps/backtest 的 backend 根，再指向新 DDD 引擎）
def _locate_library_dir() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "src" / "apps" / "backtest" / "infrastructure" / "backtrader_engine" / "strategies" / "library"
        if cand.is_dir():
            return cand
    return (
        here.parents[1]
        / "src"
        / "apps"
        / "backtest"
        / "infrastructure"
        / "backtrader_engine"
        / "strategies"
        / "library"
    )


_LIB_DIR = _locate_library_dir()


# ─── 文件读取工具 ──────────────────────────────────────────────────────────────


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


# ─── 轻量 YAML 解析（key: value + 一层嵌套，无需 pyyaml）─────────────────────


def _parse_simple_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    result: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(0, result)]
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.split("#")[0].rstrip()  # 去行尾注释
        if not line or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip(" "))
        key_part, _, value_part = line.strip().partition(":")
        key_part = key_part.strip()
        value_part = value_part.strip().strip("\"'")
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
                with contextlib.suppress(ValueError):
                    normalized = float(normalized)
        current[key_part] = normalized
    return result


# ─── Python params 提取 ─────────────────────────────────────────────────────

_CLASS_RE = re.compile(
    r"class\s+([A-Za-z_]\w*)\s*\([^)]*(?:bt\.Strategy|Strategy)[^)]*\)\s*:",
    re.MULTILINE,
)
_PARAMS_BLOCK_RE = re.compile(r"params\s*=\s*\((.*?)\)", re.DOTALL)
_PARAM_TUPLE_RE = re.compile(r"\(\s*['\"]([A-Za-z_]\w*)['\"],\s*([^\n\r)]*?)\s*\)\s*,?")


def _parse_python_literal(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return ""
    low = val.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        pass
    return val.strip("'\"")


_TYPE_MAP: dict[type, str] = {bool: "boolean", int: "integer", float: "number"}


def _normalize_param(name: str, default: Any) -> dict[str, Any]:
    return {
        "name": name,
        "label": name.replace("_", " ").title(),
        "default": default,
        "type": _TYPE_MAP.get(type(default), "text"),
    }


def _extract_params_from_code(code: str) -> list[dict[str, Any]]:
    m = _PARAMS_BLOCK_RE.search(code)
    if not m:
        return []
    return [
        _normalize_param(name, _parse_python_literal(raw_val)) for name, raw_val in _PARAM_TUPLE_RE.findall(m.group(1))
    ]


# ─── 资产类型推断 ────────────────────────────────────────────────────────────

_ASSET_HINTS = [
    ("options", re.compile(r"option|strike_price|expiry_date|\bcall\b|\bput\b", re.I)),
    ("futures", re.compile(r"margin_ratio|contract_multiplier|futures|\bIF\d|\bIC\d|\brb\d", re.I)),
]


def _infer_asset(text: str) -> str:
    for asset, pat in _ASSET_HINTS:
        if pat.search(text):
            return asset
    return "stock"


# ─── 主构建函数 ─────────────────────────────────────────────────────────────────


def build_strategy_manifest() -> list[dict[str, Any]]:
    """
    扫描 library/ 目录，构建供 bridge/library API 使用的策略清单。
    每个条目包含：id, category, name, title, description, params,
                  readme, files, code_snippet, source, asset, strategy_class
    """
    manifests: list[dict[str, Any]] = []
    if not _LIB_DIR.exists():
        return manifests

    for subdir in sorted(_LIB_DIR.iterdir()):
        if not subdir.is_dir():
            continue

        # 读元数据
        config = _parse_simple_yaml(subdir / "config.yaml")
        strategy_meta = config.get("strategy", {}) if isinstance(config.get("strategy"), dict) else {}
        readme = _read_text(subdir / "README.md")

        # 找策略主文件
        py_files = sorted(subdir.glob("strategy_*.py"))
        primary_file: Path | None = py_files[0] if py_files else None
        code = _read_text(primary_file) if primary_file else ""

        # 类名
        class_match = _CLASS_RE.search(code)
        strategy_class_name = class_match.group(1) if class_match else ""

        # 参数：优先 config.yaml，备选代码中提取
        config_params_raw = config.get("params", {})
        if isinstance(config_params_raw, dict) and config_params_raw:
            params = [_normalize_param(k, v) for k, v in config_params_raw.items()]
        else:
            params = _extract_params_from_code(code)

        # 显示名 & 描述
        display_name: str = strategy_meta.get("name") or subdir.name  # type: ignore[assignment]
        description: str = strategy_meta.get("description", "")  # type: ignore[assignment]

        manifests.append(
            {
                "id": subdir.name,  # e.g. "002_dual_ma"
                "category": "backtest",  # 全部来自 backtest 目录
                "name": subdir.name,
                "title": display_name,
                "description": description,
                "params": params,
                "raw_params": config_params_raw if isinstance(config_params_raw, dict) else {},
                "data": config.get("data", {}) if isinstance(config.get("data"), dict) else {},
                "backtest": config.get("backtest", {}) if isinstance(config.get("backtest"), dict) else {},
                "readme": readme,
                "files": [p.name for p in subdir.iterdir() if p.is_file()],
                "source_path": str(subdir),
                "code_snippet": code,
                "source": "library",
                "author": strategy_meta.get("author", "backtrader_web"),
                "asset": _infer_asset(code or readme),
                "indicators": [],
                "strategy_class": strategy_class_name,
            }
        )

    return manifests
