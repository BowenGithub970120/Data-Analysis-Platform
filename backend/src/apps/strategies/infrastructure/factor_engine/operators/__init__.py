"""
算子库 — 因子引擎 operators 模块

三层分级:
- level0_core:  基础工具 (RD/REF/MA/EMA/SUM/DELAY/SIGN/ABS/LOG...)
- level1_apply: 应用算子 (RANK/STDDEV/CORRELATION/TS_RANK/DELTA/CROSS/IF...)
- level2_indicator: 技术指标 (MACD/KDJ/RSI/BOLL/ATR/CCI/DMI...)

通过 registry 按名称查找算子函数。
"""

from .registry import FULL_REGISTRY, get_operator, list_operators

__all__ = ["get_operator", "list_operators", "FULL_REGISTRY"]
