"""
回测工具函数
============

从 backtrader_router.py 提取的通用辅助函数，
供多个模块复用。
"""

import math
from typing import Any


def parse_summary_metric(summary: dict[str, Any] | None, key: str) -> float | None:
    """从 summary 字典中提取数值型指标，兼容百分比字符串。"""
    if not summary:
        return None
    value = summary.get(key)
    if value is None:
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace("%", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def history_to_number(value: Any) -> float:
    """将任意值安全转为 float，NaN/Inf/None 均返回 0.0。"""
    if value is None:
        return 0.0
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, int | float):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return 0.0
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace("%", "").replace(",", "").strip()
        if not cleaned:
            return 0.0
        try:
            parsed = float(cleaned)
            if math.isnan(parsed) or math.isinf(parsed):
                return 0.0
            return parsed
        except ValueError:
            return 0.0
    return 0.0
