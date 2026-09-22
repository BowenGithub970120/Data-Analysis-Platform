from __future__ import annotations

CANONICAL_SOURCES = {"akshare", "xtquant", "csv", "xqshare", "tushare"}


def normalize_quant_source(source: str | None, *, allow_csv: bool = False) -> str:
    value = (source or "").strip().lower()

    if value in {"", "auto", "market"}:
        return "akshare"
    if value == "qmt":
        return "xtquant"
    if value == "csv":
        return "csv" if allow_csv else "akshare"
    if value in CANONICAL_SOURCES:
        if value == "csv" and not allow_csv:
            return "akshare"
        return value
    return "akshare"


def normalize_backtest_source(source: str | None) -> str:
    return normalize_quant_source(source, allow_csv=True)
