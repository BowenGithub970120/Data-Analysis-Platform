"""
quant_bridge.template_registry
================================
构建策略迁移清单（bridge/library 与 quant-bridge/templates 端点的数据源）。

单一真源（2026-11-02）：数据来自 ``data/app/unified.db`` 的 ``quant_strategies`` 表，
筛选 ``owner_scope='system'`` 且 ``origin='library'`` 的行。预置策略的代码与元数据
以数据库为准，不再在运行时扫描 ``backtrader_engine/strategies/library/`` 文件系统。

文件系统的 ``library/`` 目录仅作为「一次性种子」由
``backend/scripts/import_library_strategies.py`` 写入 DB，运行时端点不再读磁盘。

本模块保留的纯函数（_infer_asset / _CLASS_RE 等）仅用于从已入库的 code 文本派生
asset / strategy_class，不产生任何文件 IO。
"""

from __future__ import annotations

import contextlib
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# library/ 在项目内的位置（向上查找 backtrader_engine，适配多种目录层级）。
# 仅保留用于兼容/内部工具，运行时清单构建已不再依赖它。
def _locate_library_dir() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "backtrader_engine" / "strategies" / "library"
        if cand.is_dir():
            return cand
    return here.parents[1] / "backtrader_engine" / "strategies" / "library"


_LIB_DIR = _locate_library_dir()


# ─── 文件读取工具（保留：被既有单元测试覆盖，运行时不再使用）─────────────────────


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


# ─── 轻量 YAML 解析（key: value + 一层嵌套，无需 pyyaml）────────────────────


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
    return val.strip("\"'")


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


# ─── DB 字段派生 ─────────────────────────────────────────────────────────────


def _extract_class_name(code: str) -> str:
    """从策略源码提取主策略类名（与文件系统时代一致）。"""
    m = _CLASS_RE.search(code or "")
    return m.group(1) if m else ""


# ─── 主构建函数（DB 单一真源）────────────────────────────────────────────────


def build_strategy_manifest() -> list[dict[str, Any]]:
    """
    策略迁移清单（bridge/library 与 quant-bridge/templates 端点数据源）。

    单一真源：quant_strategies 表 owner_scope='system' 且 origin='library' 的行。
    不再扫描 library/ 文件系统；code / 元数据全部以 DB 为准。
    """
    from backend.src.db.engine import SessionLocal
    from backend.src.db.models.strategy import Strategy
    from backend.src.shared.common.strategy_meta import normalize_params

    try:
        with SessionLocal() as db:
            rows = (
                db.query(Strategy)
                .filter(
                    Strategy.owner_scope == "system",
                    Strategy.origin == "library",
                    Strategy.deleted_at.is_(None),
                )
                .order_by(Strategy.id)
                .all()
            )
            manifests: list[dict[str, Any]] = []
            for r in rows:
                code = r.code or ""
                readme = r.readme or ""
                params = normalize_params(r.params)
                manifests.append(
                    {
                        "id": r.id,
                        "category": r.category or "backtest",
                        "name": r.name or r.id,
                        "title": r.name or r.id,
                        "description": r.description or "",
                        "params": params,
                        "raw_params": {p["name"]: p["default"] for p in params},
                        "data": {},
                        "backtest": {},
                        "readme": readme,
                        "files": [],
                        "source_path": r.source_ref or "",
                        "code_snippet": code,
                        "source": "library",
                        "author": r.author or "backtrader_web",
                        "asset": _infer_asset(code or readme),
                        "indicators": [],
                        "strategy_class": _extract_class_name(code),
                    }
                )
            return manifests
    except Exception as e:  # noqa: BLE001 — 端点降级为返回空清单，避免整页崩溃
        logger.error("build_strategy_manifest DB 读取失败: %s", e, exc_info=True)
        return []
