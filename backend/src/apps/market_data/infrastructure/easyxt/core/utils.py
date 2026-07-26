"""
EasyXT 工具函数
==============
与现有项目工具函数完全独立，不修改 backend/utils 的任何内容。
"""

import logging
import re

logger = logging.getLogger(__name__)


# ── 标的代码格式化 ──────────────────────────────────────────────────────────────

_EXCHANGE_MAP = {
    "6": "SH",  # 上证：6开头
    "0": "SZ",  # 深证：0开头
    "3": "SZ",  # 深证创业板：3开头
    "8": "BJ",  # 北交所：8开头
    "4": "BJ",  # 北交所：4开头
}


def format_symbol(symbol: str, exchange: str | None = None) -> str:
    """
    将股票代码规范化为 XXXXXX.XX 格式。

    Examples:
        format_symbol("000001")      → "000001.SZ"
        format_symbol("600036")      → "600036.SH"
        format_symbol("000001.SZ")   → "000001.SZ"  （已规范，直接返回）
        format_symbol("000001", "SZ") → "000001.SZ"  （手动指定交易所）
    """
    symbol = symbol.strip().upper()

    # 已含交易所后缀 → 直接返回
    if "." in symbol:
        return symbol

    code = re.sub(r"\D", "", symbol)  # 仅保留数字
    if len(code) != 6:
        logger.warning("format_symbol: 代码长度不为6，返回原值: %s", symbol)
        return symbol

    if exchange:
        return f"{code}.{exchange.upper()}"

    suffix = _EXCHANGE_MAP.get(code[0], "SZ")
    return f"{code}.{suffix}"


def parse_period(period: str) -> str:
    """
    将周期字符串规范化为 xtquant 接受的格式。

    Examples:
        parse_period("1d")  → "1d"
        parse_period("1D")  → "1d"
        parse_period("1m")  → "1m"
        parse_period("60m") → "60m"
    """
    period = period.strip().lower()
    _known = {"1m", "5m", "15m", "30m", "60m", "1h", "1d", "1w", "1M"}
    if period in _known:
        return period
    # 尝试规范化：去掉空格
    normalized = re.sub(r"\s+", "", period)
    return normalized


# ── 安全类型转换 ────────────────────────────────────────────────────────────────


def safe_float(value, default: float = 0.0) -> float:
    """安全转换为 float，失败时返回 default。"""
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default: int = 0) -> int:
    """安全转换为 int，失败时返回 default。"""
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


# ── 数据清洗 ────────────────────────────────────────────────────────────────────


def clean_market_data(data: dict) -> dict:
    """
    清洗行情数据，统一字段名称和类型。
    返回标准化的行情字典。
    """
    mapping = {
        "lastPrice": "price",
        "last_price": "price",
        "open": "open",
        "high": "high",
        "low": "low",
        "close": "close",
        "volume": "volume",
        "amount": "amount",
        "pct_chg": "pct_change",
        "pctChg": "pct_change",
    }
    cleaned = {}
    for raw_key, std_key in mapping.items():
        if raw_key in data:
            cleaned[std_key] = safe_float(data[raw_key])
    # 保留未映射字段
    for k, v in data.items():
        if k not in mapping and k not in cleaned:
            cleaned[k] = v
    return cleaned


def timestamp_to_str(ts, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """将时间戳（int/float）转为字符串。"""
    import datetime

    try:
        if isinstance(ts, int | float):
            return datetime.datetime.fromtimestamp(ts / 1000 if ts > 1e10 else ts).strftime(fmt)
        return str(ts)
    except Exception as _exc:
        logger.exception("Suppressed error in utils")
        return str(ts)
