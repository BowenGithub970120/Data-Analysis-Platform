"""Console 大屏摘要聚合查询处理器

聚合全球肉牛产业 KPI 指标 + 地图气泡数据，
供前端 /dashboard/console 大屏首屏使用。

数据源（全部使用项目标准路径）：
  - USDA PS&D 全球供需 (global_psd.db → psd_raw 表)
  - 牧集宏观数据 (market_prices.db → mooket_macro_data 表)
  - CPI 预测缓存 (macro_analysis 磁盘缓存 latest_result.json)

策略：各数据源独立查询，任一失败返回 null，不影响其他字段。
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from typing import Any

from backend.core.config import settings

logger = logging.getLogger(__name__)

# ── 数据库路径（使用项目标准配置） ──
_GLOBAL_PSD_DB = settings.DB_PATH_GLOBAL_PSD  # data/app/global_psd.db
_MARKET_PRICES_DB = settings.DB_PATH_MARKET_PRICES  # data/app/market_prices.db

# ── 15 国地图气泡坐标 (lat, lng) ──
_COUNTRY_COORDS: dict[str, tuple[float, float]] = {
    "brazil": (-10.0, -55.0),
    "argentina": (-34.0, -64.0),
    "uruguay": (-32.5, -55.8),
    "usa": (38.0, -97.0),
    "canada": (56.0, -106.0),
    "australia": (-25.0, 133.0),
    "new_zealand": (-41.0, 174.0),
    "europe": (50.0, 10.0),
    "mexico": (23.0, -102.0),
    "paraguay": (-23.0, -58.0),
    "india": (21.0, 78.0),
    "japan": (36.0, 138.0),
    "korea": (36.5, 127.8),
    "south_africa": (-30.0, 24.0),
    "uk": (54.0, -2.0),
}

# ── 国家中英文名 + PS&D country_code 映射 ──
_COUNTRY_INFO: dict[str, dict[str, str]] = {
    "brazil": {"en": "Brazil", "cn": "巴西", "iso": "BRA", "psd": "BR"},
    "argentina": {"en": "Argentina", "cn": "阿根廷", "iso": "ARG", "psd": "AR"},
    "uruguay": {"en": "Uruguay", "cn": "乌拉圭", "iso": "URY", "psd": "UY"},
    "usa": {"en": "United States", "cn": "美国", "iso": "USA", "psd": "US"},
    "canada": {"en": "Canada", "cn": "加拿大", "iso": "CAN", "psd": "CA"},
    "australia": {"en": "Australia", "cn": "澳大利亚", "iso": "AUS", "psd": "AS"},
    "new_zealand": {"en": "New Zealand", "cn": "新西兰", "iso": "NZL", "psd": "NZ"},
    "europe": {"en": "European Union", "cn": "欧盟", "iso": "EUU", "psd": "EU"},
    "mexico": {"en": "Mexico", "cn": "墨西哥", "iso": "MEX", "psd": "MX"},
    "paraguay": {"en": "Paraguay", "cn": "巴拉圭", "iso": "PRY", "psd": "PY"},
    "india": {"en": "India", "cn": "印度", "iso": "IND", "psd": "IN"},
    "japan": {"en": "Japan", "cn": "日本", "iso": "JPN", "psd": "JP"},
    "korea": {"en": "South Korea", "cn": "韩国", "iso": "KOR", "psd": "KS"},
    "south_africa": {"en": "South Africa", "cn": "南非", "iso": "ZAF", "psd": "SF"},
    "uk": {"en": "United Kingdom", "cn": "英国", "iso": "GBR", "psd": "UK"},
}

# PS&D attribute_label → 中文指标名映射
_PSD_PRODUCTION = "Production"
_PSD_EXPORTS = "Exports"
_PSD_IMPORTS = "Imports"
_PSD_CONSUMPTION = "Domestic Consumption"

# 牛肉商品代码
_BEEF_COMMODITY_CODE = "0111000"


async def get_console_summary() -> dict[str, Any]:
    """聚合 Console 大屏摘要数据。

    并发查询各数据源，任一失败返回 null/默认值。
    返回结构: { "kpi": {...}, "map_data": [...] }
    """
    results = await asyncio.gather(
        _get_global_production(),
        _get_global_trade(),
        _get_china_import(),
        _get_cpi_forecast(),
        _get_live_cattle_index(),
        return_exceptions=True,
    )

    production, trade, china_import, cpi, cattle_index = [
        (r if not isinstance(r, Exception) else None) for r in results
    ]

    kpi = {
        "global_production": production or _null_kpi("USDA PS&D"),
        "global_trade": trade or _null_kpi("USDA FAS"),
        "china_import": china_import or _null_kpi("牧集/海关"),
        "cpi_forecast": cpi or _null_kpi("SARIMAX"),
        "live_cattle_index": cattle_index or _null_kpi("牧集/CEPEA"),
    }

    map_data = _build_map_data()

    return {"kpi": kpi, "map_data": map_data}


def _null_kpi(source: str) -> dict[str, Any]:
    """返回空 KPI 结构"""
    return {
        "value": None,
        "unit": "",
        "yoy_pct": None,
        "yoy_direction": None,
        "source": source,
        "year": None,
    }


def _query_psd_raw(attribute_label: str, country_code: str | None = None) -> list[dict[str, Any]]:
    """从 psd_raw 表查询数据。

    Args:
        attribute_label: 指标名 (Production / Exports / Imports / Domestic Consumption)
        country_code: 国家代码 (BR / US / ...), None=全部国家汇总

    Returns:
        按 market_year DESC 排序的记录列表
    """
    if not _GLOBAL_PSD_DB.exists():
        return []

    conn = sqlite3.connect(str(_GLOBAL_PSD_DB), timeout=30)
    conn.row_factory = sqlite3.Row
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
                """SELECT market_year, SUM(value) as value, unit_desc, MAX(is_forecast) as is_forecast
                   FROM psd_raw
                   WHERE commodity_code = ? AND attribute_label = ?
                   GROUP BY market_year
                   ORDER BY market_year DESC LIMIT 3""",
                (_BEEF_COMMODITY_CODE, attribute_label),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


async def _get_global_production() -> dict[str, Any] | None:
    """从 USDA PS&D 获取全球牛肉产量（汇总所有国家）"""
    try:

        def _query():
            rows = _query_psd_raw(_PSD_PRODUCTION)
            if not rows:
                return None
            latest = rows[0]
            prev = rows[1] if len(rows) > 1 else None
            val = latest["value"]
            prev_val = prev["value"] if prev else None
            yoy_pct = None
            if prev_val and val:
                yoy_pct = round((val - prev_val) / prev_val * 100, 1)
            return {
                "value": round(val / 1000, 1) if val else None,
                "unit": "百万吨",
                "yoy_pct": yoy_pct,
                "yoy_direction": "up" if yoy_pct and yoy_pct > 0 else "down" if yoy_pct else None,
                "source": "USDA PS&D",
                "year": str(latest["market_year"]),
            }

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: 全球产量查询失败", exc_info=True)
        return None


async def _get_global_trade() -> dict[str, Any] | None:
    """从 USDA PS&D 获取全球牛肉出口量（汇总所有国家）"""
    try:

        def _query():
            rows = _query_psd_raw(_PSD_EXPORTS)
            if not rows:
                return None
            latest = rows[0]
            prev = rows[1] if len(rows) > 1 else None
            val = latest["value"]
            prev_val = prev["value"] if prev else None
            yoy_pct = None
            if prev_val and val:
                yoy_pct = round((val - prev_val) / prev_val * 100, 1)
            return {
                "value": round(val / 1000, 1) if val else None,
                "unit": "百万吨",
                "yoy_pct": yoy_pct,
                "yoy_direction": "up" if yoy_pct and yoy_pct > 0 else "down" if yoy_pct else None,
                "source": "USDA FAS",
                "year": str(latest["market_year"]),
            }

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: 全球贸易量查询失败", exc_info=True)
        return None


async def _get_china_import() -> dict[str, Any] | None:
    """从牧集宏观数据获取中国牛肉进口量"""
    try:
        if not _MARKET_PRICES_DB.exists():
            return None

        def _query():
            conn = sqlite3.connect(str(_MARKET_PRICES_DB), timeout=30)
            conn.row_factory = sqlite3.Row
            try:
                # 精确匹配 '中国牛肉进口量' factor_name
                rows = conn.execute(
                    """SELECT date, metric_value FROM mooket_macro_data
                       WHERE factor_name = '中国牛肉进口量'
                       ORDER BY date DESC LIMIT 25"""
                ).fetchall()
                if not rows:
                    return None
                # 最近12条记录合计（月频数据 ≈ 近一年）
                latest_year = sum(r["metric_value"] or 0 for r in rows[:12])
                prev_year = sum(r["metric_value"] or 0 for r in rows[12:24]) if len(rows) > 12 else None
                yoy_pct = None
                if prev_year and latest_year:
                    yoy_pct = round((latest_year - prev_year) / prev_year * 100, 1)
                return {
                    "value": round(latest_year, 1) if latest_year else None,
                    "unit": "万吨",
                    "yoy_pct": yoy_pct,
                    "yoy_direction": "up" if yoy_pct and yoy_pct > 0 else "down" if yoy_pct else None,
                    "source": "牧集/海关",
                    "year": str(rows[0]["date"][:4]) if rows else None,
                }
            finally:
                conn.close()

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: 中国进口量查询失败", exc_info=True)
        return None


async def _get_cpi_forecast() -> dict[str, Any] | None:
    """获取 CPI 预测值（从 macro_analysis 磁盘缓存）"""
    try:
        from backend.src.apps.macro_analysis.infrastructure.result_cache import ResultCache

        def _load():
            cache = ResultCache()
            return cache.load()

        report = await asyncio.to_thread(_load)
        if report is None or not report.forecast:
            return None

        # 取最后一个预测点
        last_point = report.forecast[-1]
        forecast_val = last_point.forecast
        if forecast_val is None:
            return None
        direction = "up" if forecast_val > 0 else "down" if forecast_val < 0 else None
        return {
            "value": round(forecast_val, 1),
            "unit": "%",
            "yoy_pct": round(forecast_val, 1),
            "yoy_direction": direction,
            "source": "SARIMAX",
            "note": f"次月CPI预测 ({last_point.date})",
        }
    except Exception:
        logger.warning("Console summary: CPI 预测查询失败", exc_info=True)
        return None


async def _get_live_cattle_index() -> dict[str, Any] | None:
    """从牧集数据获取活牛价格指数（巴西胴体价格）"""
    try:
        if not _MARKET_PRICES_DB.exists():
            return None

        def _query():
            conn = sqlite3.connect(str(_MARKET_PRICES_DB), timeout=30)
            conn.row_factory = sqlite3.Row
            try:
                # 使用实际 factor_name: 巴西当地活牛胴体价格指数
                rows = conn.execute(
                    """SELECT date, metric_value, change_ratio
                       FROM mooket_macro_data
                       WHERE factor_name = '巴西当地活牛胴体价格指数'
                       ORDER BY date DESC LIMIT 30"""
                ).fetchall()
                if not rows:
                    return None
                latest_val = rows[0]["metric_value"]
                # change_ratio 是日环比，用最近一条作为趋势
                change_ratio = rows[0]["change_ratio"]
                if change_ratio is not None:
                    yoy_pct = round(change_ratio, 1)
                    direction = "up" if yoy_pct > 0 else "down" if yoy_pct < 0 else None
                else:
                    yoy_pct = None
                    direction = None
                return {
                    "value": round(latest_val, 2) if latest_val else None,
                    "unit": "美元/千克",
                    "yoy_pct": yoy_pct,
                    "yoy_direction": direction,
                    "source": "CEPEA/牧集",
                    "note": "巴西活牛胴体",
                }
            finally:
                conn.close()

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: 活牛价格指数查询失败", exc_info=True)
        return None


def _build_map_data() -> list[dict[str, Any]]:
    """构建地图气泡数据

    从 psd_raw 查询各国产量，失败时使用近似值。
    """
    # 先尝试从 psd_raw 获取各国实际产量
    country_production: dict[str, float | None] = {}

    try:
        if _GLOBAL_PSD_DB.exists():
            conn = sqlite3.connect(str(_GLOBAL_PSD_DB), timeout=30)
            conn.row_factory = sqlite3.Row
            try:
                # 查询最新年份各国产量
                rows = conn.execute(
                    """SELECT country_code, market_year, value
                       FROM psd_raw
                       WHERE commodity_code = ? AND attribute_label = ?
                       AND market_year = (SELECT MAX(market_year) FROM psd_raw WHERE commodity_code = ?)
                       ORDER BY value DESC""",
                    (_BEEF_COMMODITY_CODE, _PSD_PRODUCTION, _BEEF_COMMODITY_CODE),
                ).fetchall()

                # 建立 psd_code → production 映射
                psd_prod: dict[str, float] = {}
                for r in rows:
                    code = r["country_code"]
                    val = r["value"]
                    if val:
                        psd_prod[code] = val / 1000  # 千吨 → 百万吨

                # 将 psd_prod 映射到 country_id
                for country_id, info in _COUNTRY_INFO.items():
                    psd_code = info.get("psd", "")
                    country_production[country_id] = psd_prod.get(psd_code)
            finally:
                conn.close()
    except Exception:
        logger.warning("Console summary: 地图产量数据查询失败，使用近似值", exc_info=True)

    # 近似值 fallback（USDA PS&D 公开数据）
    approx_production: dict[str, float] = {
        "brazil": 10.5,
        "usa": 12.8,
        "europe": 7.5,
        "china": 7.2,
        "argentina": 3.1,
        "india": 4.2,
        "australia": 2.4,
        "mexico": 2.1,
        "canada": 1.5,
        "new_zealand": 0.7,
        "uruguay": 0.6,
        "paraguay": 0.6,
        "uk": 0.9,
        "japan": 0.5,
        "korea": 0.3,
        "south_africa": 1.1,
    }

    map_data = []
    for country_id, coords in _COUNTRY_COORDS.items():
        info = _COUNTRY_INFO.get(country_id, {"en": country_id, "cn": country_id, "iso": ""})
        prod_val = country_production.get(country_id)
        if prod_val is None:
            prod_val = approx_production.get(country_id)

        map_data.append(
            {
                "country": info["en"],
                "country_id": country_id,
                "country_cn": info["cn"],
                "iso_code": info["iso"],
                "production": prod_val,
                "production_unit": "百万吨",
                "lat": coords[0],
                "lng": coords[1],
            }
        )

    return map_data
