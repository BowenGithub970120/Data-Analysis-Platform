"""
安全的 JSON 序列化工具
========================
解决 Python float('inf') / float('nan') 无法序列化为 JSON 的问题。

提供：
  - SafeJSONResponse：自定义 JSONResponse，自动将 inf/nan 替换为 null
  - sanitize_for_json()：递归清理 dict/list 中的非有限浮点数
  - safe_json_dumps()：等价于 json.dumps 但对 inf/nan 容错
"""

import json
import math
from typing import Any

from fastapi.responses import JSONResponse


def sanitize_for_json(obj: Any) -> Any:
    """递归清理 dict/list 中的 NaN / Inf 浮点数，替换为 None（JSON null）。"""
    if isinstance(obj, float):
        return None if not math.isfinite(obj) else obj
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(sanitize_for_json(v) for v in obj)
    # numpy 标量
    try:
        import numpy as np

        if isinstance(obj, (np.floating, np.integer)):
            fv = float(obj)
            return None if not math.isfinite(fv) else fv
        if isinstance(obj, np.bool_):
            return bool(obj)
    except ImportError:
        pass
    return obj


def safe_json_dumps(obj: Any, **kwargs) -> str:
    """json.dumps 的安全版本：自动将 inf/nan 替换为 null。"""
    return json.dumps(sanitize_for_json(obj), **kwargs)


class SafeJSONResponse(JSONResponse):
    """自定义 JSONResponse，自动处理 inf/nan 浮点值。

    用法：在 FastAPI 应用创建时设置 default_response_class=SafeJSONResponse
    """

    def render(self, content: Any) -> bytes:
        cleaned = sanitize_for_json(content)
        return json.dumps(
            cleaned,
            ensure_ascii=False,
            allow_nan=False,
            indent=None,
            separators=(",", ":"),
        ).encode("utf-8")
