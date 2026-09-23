"""Dashboard 基础设施层 — sqlite 数据读取器。

将 application 层原本直连 sqlite 的只读查询下沉到基础设施层，
application 层（console_query_handler.py）只负责聚合编排与业务计算。

数据源（项目标准路径）：
  - USDA PS&D 全球供需 (global_psd.db → psd_raw 表)
  - 牧集宏观数据 (market_prices.db → mooket_macro_data 表)
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from backend.src.shared.core.config import settings

# 数据库路径（项目标准配置）
_GLOBAL_PSD_DB: Path = settings.DB_PATH_GLOBAL_PSD  # data/app/global_psd.db
_MARKET_PRICES_DB: Path = settings.DB_PATH_MARKET_PRICES  # data/app/market_prices.db

# 牛肉商品代码（USDA PS&D）
_BEEF_COMMODITY_CODE = "0111000"

# PS&D 指标名
PSD_PRODUCTION = "Production"


def _connect(db_path: Path) -> sqlite3.Connection:
    """建立只读查询连接"""
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def query_psd_raw(attribute_label: str, country_code: str | None = None) -> list[dict[str, Any]]:
    """从 psd_raw 表查询指定指标。

    Args:
        attribute_label: 指标名 (Production / Exports / Imports / Domestic Consumption)
        country_code: 国家代码 (BR / US / ...)，None=全部国家汇总

    Returns:
        按 market_year DESC 排序的记录列表（最近 3 条）
    """
    if not _GLOBAL_PSD_DB.exists():
        return []

    conn = _connect(_GLOBAL_PSD_DB)
    try:
        if country_code:
            rows = conn.execute(
                """SELECT market_year, value, unit_desc, is_forecast
                   FROM psd_raw
                   WHERE commodity_code = ? AND country_code = ? AND attribute_label = ?
                   ORDER BY market_year DESC LIMIT 3""",
                (_BEEF_COMMODITY_CODE, country_code, attribute_label),
            ).fetchall()
        else:
            # 汇总所有国家的指定指标
            rows = conn.execute(
                """SELECT market_year, SUM(value) AS value, unit_desc, MAX(is_forecast) AS is_forecast
                   FROM psd_raw
                   WHERE commodity_code = ? AND attribute_label = ?
                   GROUP BY market_year
                   ORDER BY market_year DESC LIMIT 3""",
                (_BEEF_COMMODITY_CODE, attribute_label),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def query_mooket_macro(factor_name: str, limit: int, *, include_change_ratio: bool = False) -> list[dict[str, Any]]:
    """从 mooket_macro_data 表查询指定因子的时间序列。

    Args:
        factor_name: 因子名（如 '中国牛肉进口量'）
        limit: 返回最近 N 条
        include_change_ratio: 是否包含 change_ratio 字段

    Returns:
        按 date DESC 排序的记录列表
    """
    if not _MARKET_PRICES_DB.exists():
        return []

    columns = "date, metric_value, change_ratio" if include_change_ratio else "date, metric_value"
    conn = _connect(_MARKET_PRICES_DB)
    try:
        rows = conn.execute(
            f"""SELECT {columns} FROM mooket_macro_data
                WHERE factor_name = ?
                ORDER BY date DESC LIMIT ?""",
            (factor_name, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def query_country_production() -> dict[str, float]:
    """查询各国牛肉产量（最新 market_year）。

    Returns:
        psd_code → 百万吨 映射
    """
    if not _GLOBAL_PSD_DB.exists():
        return {}

    conn = _connect(_GLOBAL_PSD_DB)
    try:
        rows = conn.execute(
            """SELECT country_code, value
               FROM psd_raw
               WHERE commodity_code = ? AND attribute_label = ?
                 AND market_year = (SELECT MAX(market_year) FROM psd_raw WHERE commodity_code = ?)
               ORDER BY value DESC""",
            (_BEEF_COMMODITY_CODE, PSD_PRODUCTION, _BEEF_COMMODITY_CODE),
        ).fetchall()

        result: dict[str, float] = {}
        for r in rows:
            code = r["country_code"]
            val = r["value"]
            if code and val:
                result[code] = val / 1000  # 千吨 → 百万吨
        return result
    finally:
        conn.close()
