"""
Scrapy 项目公共工具函数 — 日期解析、关键词匹配等。
"""

import re
from datetime import datetime

# ── 西班牙语月份映射 ──────────────────────────────────────────
_MONTH_ES = {
    "enero": "01",
    "febrero": "02",
    "marzo": "03",
    "abril": "04",
    "mayo": "05",
    "junio": "06",
    "julio": "07",
    "agosto": "08",
    "septiembre": "09",
    "octubre": "10",
    "noviembre": "11",
    "diciembre": "12",
    "ene": "01",
    "feb": "02",
    "mar": "03",
    "abr": "04",
    "may": "05",
    "jun": "06",
    "jul": "07",
    "ago": "08",
    "sep": "09",
    "oct": "10",
    "nov": "11",
    "dic": "12",
}

# ── 日期正则 ──────────────────────────────────────────────────
_DATE_RE_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_DATE_RE_DMY = re.compile(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})")
_DATE_RE_LONG = re.compile(r"(\d{1,2})\s+de\s+(\w+)\s+de\s+(\d{4})", re.IGNORECASE)

# ── strptime 回退格式 ─────────────────────────────────────────
_FALLBACK_FORMATS = (
    "%B %d, %Y",
    "%b %d, %Y",
    "%B %Y",
    "%d %B %Y",
    "%d %b %Y",
    "%m/%d/%Y",
    "%d/%m/%Y",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%dT%H:%M:%S",
)


def normalize_date(raw: str, formats: tuple = None) -> str:
    """
    标准化日期字符串为 YYYY-MM-DD 格式（英文为主）。

    Args:
        raw: 原始日期字符串
        formats: 可选的日期格式元组，默认为常用英文日期格式

    Returns:
        标准化后的日期字符串，解析失败返回空字符串
    """
    if not raw:
        return ""
    raw = raw.strip()

    m = _DATE_RE_ISO.search(raw)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    if formats is None:
        formats = _FALLBACK_FORMATS

    for fmt in formats:
        try:
            return datetime.strptime(raw[:20], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue

    return ""


def parse_date_multi(raw: str, default: str = "") -> str:
    """
    多格式日期解析（统一 inac / fegasacruz / normalize_date）。

    支持的格式（按优先级）：
      1. YYYY-MM-DD（ISO）
      2. DD/MM/YYYY 或 DD-MM-YYYY
      3. "12 de enero de 2024"（西班牙语长格式）
      4. strptime 回退格式

    Args:
        raw: 原始日期字符串
        default: 解析失败时的默认值（空串 → 返回今日日期）

    Returns:
        YYYY-MM-DD 格式字符串
    """
    if not raw:
        return default or datetime.now().strftime("%Y-%m-%d")
    raw = raw.strip()

    # 1. ISO
    m = _DATE_RE_ISO.search(raw)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    # 2. DD/MM/YYYY
    m = _DATE_RE_DMY.search(raw)
    if m:
        return f"{m.group(3)}-{m.group(2).zfill(2)}-{m.group(1).zfill(2)}"

    # 3. "NN de MES de AAAA"（西语长格式）
    m = _DATE_RE_LONG.search(raw)
    if m:
        day = m.group(1).zfill(2)
        month = _MONTH_ES.get(m.group(2).lower(), "01")
        year = m.group(3)
        return f"{year}-{month}-{day}"

    # 4. strptime 回退
    for fmt in _FALLBACK_FORMATS:
        try:
            return datetime.strptime(raw[:20], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue

    return default or datetime.now().strftime("%Y-%m-%d")
