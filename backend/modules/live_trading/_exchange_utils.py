"""
交易所客户端共享 Decimal 工具函数
==================================
提取自 bitget.py / binance.py，供所有交易所客户端复用。
"""

from __future__ import annotations

import logging
from decimal import ROUND_DOWN, Decimal
from typing import Any

logger = logging.getLogger(__name__)


def to_dec(x: Any) -> Decimal:
    """安全地将任意值转换为 Decimal。"""
    try:
        return Decimal(str(x))
    except Exception as e:
        logger.exception("Unexpected error in _exchange_utils")

        logger.exception("to_dec failed")
        return Decimal("0")


def dec_str(d: Decimal, max_decimals: int = 18, strict_precision: int | None = None) -> str:
    """
    将 Decimal 转换为精度受控的字符串。

    Args:
        d: Decimal 值
        max_decimals: 最大小数位（strict_precision 未提供时的 fallback）
        strict_precision: 严格限制到指定位数
    """
    try:
        if d == 0:
            return "0"
        normalized = d.normalize()

        if strict_precision is not None:
            try:
                prec = int(strict_precision)
                if prec < 0:
                    prec = 0
                if prec > 18:
                    prec = 18
                q = Decimal("1").scaleb(-prec)
                quantized = normalized.quantize(q, rounding=ROUND_DOWN)
                s = format(quantized, f".{prec}f")
                if "." in s:
                    s = s.rstrip("0").rstrip(".")
                return s if s else "0"
            except Exception as e:
                logger.exception("Unexpected error in _exchange_utils")

                logger.exception("dec_str strict_precision failed")
                pass

        s = format(normalized, f".{max_decimals}f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return s if s else "0"
    except Exception as e:
        logger.exception("Unexpected error in _exchange_utils")

        logger.exception("dec_str failed")
        try:
            f = float(d)
            if f == 0:
                return "0"
            if strict_precision is not None:
                try:
                    prec = int(strict_precision)
                    if 0 <= prec <= 18:
                        s = format(f, f".{prec}f")
                        if "." in s:
                            s = s.rstrip("0").rstrip(".")
                        return s if s else "0"
                except Exception as e:
                    logger.exception("Unexpected error in _exchange_utils")

                    pass
            s = format(f, f".{max_decimals}f")
            if "." in s:
                s = s.rstrip("0").rstrip(".")
            return s if s else "0"
        except Exception as e:
            logger.exception("Unexpected error in _exchange_utils")

            s = str(d)
            if "e" in s.lower() or "E" in s:
                try:
                    f = float(s)
                    if strict_precision is not None:
                        try:
                            prec = int(strict_precision)
                            if 0 <= prec <= 18:
                                s = format(f, f".{prec}f")
                                if "." in s:
                                    s = s.rstrip("0").rstrip(".")
                                return s if s else "0"
                        except Exception as e:
                            logger.exception("Unexpected error in _exchange_utils")

                            pass
                    s = format(f, f".{max_decimals}f")
                    if "." in s:
                        s = s.rstrip("0").rstrip(".")
                except Exception as e:
                    logger.exception("Unexpected error in _exchange_utils")

                    pass
            return s if s else "0"


def floor_to_step(value: Decimal, step: Decimal) -> Decimal:
    """将 Decimal 值向下取整到指定步长。"""
    if step is None:
        return value
    if value <= 0:
        return Decimal("0")
    try:
        st = Decimal(step)
    except Exception as e:
        logger.exception("Unexpected error in _exchange_utils")

        logger.exception("floor_to_step failed")
        st = Decimal("0")
    if st <= 0:
        return value
    try:
        n = (value / st).to_integral_value(rounding=ROUND_DOWN)
        return n * st
    except Exception as e:
        logger.exception("Unexpected error in _exchange_utils")

        logger.exception("floor_to_step failed")
        return Decimal("0")
