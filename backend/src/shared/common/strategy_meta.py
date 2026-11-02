"""策略参数与元数据归一化（跨 app 共享的单一真源解析层）。

## 为什么需要这一层

``quant_strategies.params`` 同一列存在两种历史形态：

* **library 行**（``origin='library'``）存列表形态
  ``[{"name": "short_period", "label": "Short Period", "default": 5, "type": "integer"}]``
* **builtin 行**（``origin='builtin'``）存字典形态
  ``{"fast_period": {"label": "快线周期", "type": "int", "default": 5, "min": 2, "max": 50}}``

DB 化改造（``25a6aae0``）后，``backtest`` 与 ``system`` 两个 app 各自在自己的
service 里手写解析，只处理了字典形态 —— 于是 121 条 library 策略的参数在
``/api/backtrader/library-strategies`` 上**静默变成空数组**。

本模块把解析收敛到一处，两个 app 共用，避免：

* app → app 直接引用（``architecture_gate`` 禁止，只允许走 ``api/``）
* 同一列在两个 app 里被解析出不同结果（这正是本次回归的根因）

## 约定

对外统一产出 **列表形态**，元素至少含 ``name`` / ``label`` / ``type`` / ``default``，
``min`` / ``max`` 有值时透传。缺失 ``type`` 时按 ``default`` 的 Python 类型推断，
与 ``library_loader._TYPE_MAP`` 保持一致。
"""

from __future__ import annotations

import json
from typing import Any

#: 与 ``library_loader._TYPE_MAP`` 一致的类型名
_TYPE_MAP: dict[type, str] = {bool: "boolean", int: "integer", float: "number"}

#: 参数字典形态下的类型别名 → 统一类型名
_TYPE_ALIASES: dict[str, str] = {
    "int": "integer",
    "float": "number",
    "bool": "boolean",
    "str": "text",
}


def infer_param_type(default: Any) -> str:
    """按默认值推断参数类型（无 ``type`` 字段时的兜底）。"""
    return _TYPE_MAP.get(type(default), "text")


def _normalize_type(raw: Any, default: Any) -> str:
    """统一类型名：先按显式 ``type``，再按别名表，最后按默认值推断。"""
    if isinstance(raw, str) and raw:
        return _TYPE_ALIASES.get(raw.lower(), raw)
    return infer_param_type(default)


def _normalize_one(name: str, spec: Any) -> dict[str, Any] | None:
    """把单个参数规格规整为统一样式；无法识别时返回 ``None``。"""
    if not isinstance(spec, dict):
        # 退化形态：``{"period": 14}`` → 只有默认值
        if isinstance(spec, (bool, int, float)):
            return {
                "name": name,
                "label": name,
                "type": infer_param_type(spec),
                "default": spec,
            }
        return None

    default = spec.get("default")
    param: dict[str, Any] = {
        "name": name,
        "label": spec.get("label") or name,
        "type": _normalize_type(spec.get("type"), default),
        "default": default,
    }
    for bound in ("min", "max"):
        if spec.get(bound) is not None:
            param[bound] = spec[bound]
    return param


def normalize_params(raw: Any) -> list[dict[str, Any]]:
    """把 ``quant_strategies.params`` 列规整为统一的参数列表。

    兼容两种历史形态：

    * 列表形态 ``[{"name": ..., "label": ..., "default": ..., "type": ...}]``
    * 字典形态 ``{"name": {"label": ..., "type": ..., "default": ..., "min": ..., "max": ...}}``

    Args:
        raw: 列的原始值（JSON 字符串、已解析对象或 ``None``）。

    Returns:
        统一形态的参数列表；无法解析时返回空列表（调用方按"无参数"处理）。
    """
    if not raw:
        return []

    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return []

    if isinstance(raw, list):
        out: list[dict[str, Any]] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            if not name:
                continue
            out.append(_normalize_one(str(name), item))
        return [p for p in out if p is not None]

    if isinstance(raw, dict):
        out = []
        for name, spec in raw.items():
            param = _normalize_one(str(name), spec)
            if param is not None:
                out.append(param)
        return out

    return []


def normalize_required_columns(raw: Any) -> list[str]:
    """把 ``quant_strategies.required_columns`` 列规整为字符串列表。

    存储形态是 JSON 数组文本；空/非法时返回空列表（调用方按"无额外列要求"处理）。
    """
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return []
    if not isinstance(raw, list):
        return []
    return [str(c) for c in raw if isinstance(c, str) and c]
