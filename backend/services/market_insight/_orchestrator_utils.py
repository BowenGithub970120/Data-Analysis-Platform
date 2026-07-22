"""
Orchestrator 内部工具函数

从 orchestrator.py 提取的纯工具函数，无业务依赖。
文件名以 _ 开头表示包内私有，不应对包外暴露。
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

# ── Sheet 名称别名（全局唯一定义）───────────────────────────────────────────────
SHEET_NAME_ALIASES: dict[str, str] = {
    "海关": "海关总署",
}


def _normalize_sheet_name(sheet_name: str | None) -> str:
    text = str(sheet_name or "").strip()
    return SHEET_NAME_ALIASES.get(text, text)


def _extract_hs_digits(product: str | None) -> str:
    matched = re.search(r"[（(](\d{4,8})[）)]", str(product or ""))
    return matched.group(1) if matched else ""


def allocate_country_forecast(total_forecast: float, shares: pd.Series) -> pd.Series:
    if shares.empty or np.isnan(total_forecast):
        return pd.Series(dtype=float)
    country_pred = (shares * total_forecast).round(0)
    diff = round(total_forecast - country_pred.sum())
    if diff != 0 and len(country_pred) > 0:
        country_pred.iloc[0] += diff
    return country_pred.sort_values(ascending=False)
