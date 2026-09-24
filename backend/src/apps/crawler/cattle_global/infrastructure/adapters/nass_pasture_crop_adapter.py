"""NASS 玉米/大豆种植进度采集适配器。

数据来源：USDA NASS Quick Stats API
API Key：已有 USDA_NASS_API_KEY (环境变量/配置)
频率：周度

采集内容：
  - Crop Progress: Corn (每周各州玉米种植/出苗/优良率)
  - Crop Progress: Soybeans (每周各州大豆种植/出苗/优良率)

输出表：cattle_usa.db / nass_crop_progress

2026-07-15 修复：
- 将同步 requests 改为 aiohttp（原 async 函数内调用同步 requests.get 导致阻塞）
- 修复 NASS API URL（移除末尾多余斜杠）
- 修复 total_inserted 按值传递问题（改为返回值累加）
- 添加 _load_env() 确保 API key 已加载
- 增加超时时间应对 NASS API 响应慢的问题
"""

from __future__ import annotations

import logging
import os
import sqlite3

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_year,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "nass_pasture_crop"

NASS_API_BASE = "https://quickstats.nass.usda.gov/api/api_GET"

# 美国各州两字母代码 → 州名映射
PASTURE_STATES: dict[str, str] = {
    "AL": "Alabama",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}

# 各州的FIPS代码（主要牧牛州优先）


async def fetch_nass_crop_progress(source_db_path: str, full_refresh: bool = False) -> dict:
    """从Quick Stats拉取作物进度数据。

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    # 确保 .env 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    api_key = os.environ.get("USDA_NASS_API_KEY", "")
    if not api_key:
        logger.error("NASS Crop: USDA_NASS_API_KEY not set")
        return {"inserted": 0, "skipped": 0, "errors": 1}

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # 建表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nass_crop_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            commodity TEXT NOT NULL,
            state_code TEXT NOT NULL,
            state_name TEXT,
            year INTEGER NOT NULL,
            week_ending TEXT NOT NULL,
            stage TEXT NOT NULL,
            value REAL,
            UNIQUE(commodity, state_code, year, week_ending, stage)
        )
    """)
    conn.commit()

    # 增量：时间窗口检查（年度数据，24h 间隔）
    if not full_refresh:
        try:
            if should_skip_api_call(conn, "nass_pasture_crop", min_interval_hours=24):
                logger.info("NASS Crop Progress: skipped due to recent fetch within 24h")
                conn.close()
                return {"inserted": 0, "skipped": 0, "errors": 0}
        except Exception as exc:
            logger.debug("NASS Crop Progress: time-window check failed, proceeding: %s", exc)

    timeout = aiohttp.ClientTimeout(total=300, connect=30)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0)"}

    async with guarded_session(timeout=timeout, headers=headers) as session:
        # 拉取玉米作物进度
        try:
            inserted = await _fetch_crop_progress(session, conn, api_key, "CORN", full_refresh=full_refresh)
            total_inserted += inserted
        except Exception as exc:
            logger.error("NASS Corn Progress: %s", exc)
            total_errors += 1

        # 拉取大豆作物进度
        try:
            inserted = await _fetch_crop_progress(session, conn, api_key, "SOYBEANS", full_refresh=full_refresh)
            total_inserted += inserted
        except Exception as exc:
            logger.error("NASS Soy Progress: %s", exc)
            total_errors += 1

    # 记录获取元数据
    try:
        last_year = get_last_year(conn, "nass_crop_progress", "year")
        record_fetch_meta(conn, "nass_pasture_crop", last_date=str(last_year) if last_year else None)
    except Exception as exc:
        logger.debug("NASS Crop Progress: failed to record fetch meta: %s", exc)

    conn.close()
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


async def _fetch_crop_progress(
    session: aiohttp.ClientSession, conn: sqlite3.Connection, api_key: str, commodity: str,
    full_refresh: bool = False,
) -> int:
    """拉取作物进度（种植/出苗/优良率）。

    NASS API 2025: class_desc 返回 "ALL CLASSES"，实际阶段信息在 short_desc 中。
    格式: "CORN - PROGRESS, MEASURED IN PCT PLANTED" → stage="PLANTED"

    Returns:
        插入行数
    """
    total_count = 0

    # 增量：查询已有最新年份，跳过已存在的年份（保留最后一年以获取新周数据）
    start_year: int = 2016
    if not full_refresh:
        try:
            last_year = get_last_year(conn, "nass_crop_progress", "year")
            if last_year is not None and last_year > start_year:
                start_year = last_year
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )

    for year in range(start_year, 2027):
        params = {
            "key": api_key,
            "commodity_desc": commodity,
            "statisticcat_desc": "PROGRESS",
            "year": str(year),
            "freq_desc": "WEEKLY",
            "format": "JSON",
        }

        try:
            async with session.get(NASS_API_BASE, params=params) as resp:
                if resp.status != 200:
                    logger.warning("NASS %s Progress %d: HTTP %d", commodity, year, resp.status)
                    continue
                data = await resp.json()
                results = data.get("data", [])

            count = 0
            for row in results:
                if not isinstance(row, dict):
                    continue
                state = row.get("state_alpha", "")
                if not state:
                    continue

                # 从 short_desc 提取阶段（class_desc 为 "ALL CLASSES" 无意义）
                short_desc = row.get("short_desc", "")
                stage = _extract_crop_stage(short_desc)
                week = row.get("week_ending", "")
                value_str = row.get("Value", "")

                if not stage or not week:
                    continue

                try:
                    value = float(str(value_str).replace(",", ""))
                except (ValueError, TypeError):
                    continue

                conn.execute(
                    """
                    INSERT INTO nass_crop_progress
                    (commodity, state_code, state_name, year, week_ending, stage, value)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(commodity, state_code, year, week_ending, stage) DO UPDATE SET
                        value=excluded.value
                    """,
                    (commodity, state, PASTURE_STATES.get(state, ""), year, week, stage, value),
                )
                count += 1

            conn.commit()
            total_count += count
            logger.info("NASS %s Progress %d: %d rows", commodity, year, count)

        except Exception as exc:
            logger.warning("NASS %s Progress %d: %s", commodity, year, exc)
            continue

    return total_count


# ━━━ 牧草状况采集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_nass_pasture_condition(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 USDA NASS Quick Stats API 拉取牧草状况数据。

    commodity_desc=PASTURELAND, statisticcat_desc=CONDITION,
    freq_desc=WEEKLY, year 范围 2016-2026.

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    # 确保 .env 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    api_key = os.environ.get("USDA_NASS_API_KEY", "")
    if not api_key:
        logger.error("NASS Pasture Condition: USDA_NASS_API_KEY not set")
        return {"inserted": 0, "skipped": 0, "errors": 1}

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # 建表（幂等）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nass_pasture_condition (
            state_code TEXT,
            state_name TEXT,
            week_ending TEXT,
            condition_class TEXT,
            condition_pct REAL,
            year INTEGER,
            data_type TEXT,
            inserted_at TEXT DEFAULT (datetime('now')),
            UNIQUE(state_code, week_ending, condition_class)
        )
    """)
    conn.commit()

    # 增量：时间窗口检查（年度数据，24h 间隔）
    if not full_refresh:
        try:
            if should_skip_api_call(conn, "nass_pasture_condition", min_interval_hours=24):
                logger.info("NASS Pasture Condition: skipped due to recent fetch within 24h")
                conn.close()
                return {"inserted": 0, "skipped": 0, "errors": 0}
        except Exception as exc:
            logger.debug("NASS Pasture Condition: time-window check failed, proceeding: %s", exc)

    timeout = aiohttp.ClientTimeout(total=300, connect=30)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0)"}

    async with guarded_session(timeout=timeout, headers=headers) as session:
        try:
            inserted = await _fetch_pasture_condition(session, conn, api_key, full_refresh=full_refresh)
            total_inserted += inserted
        except Exception as exc:
            logger.error("NASS Pasture Condition: %s", exc)
            total_errors += 1

    # 记录获取元数据
    try:
        last_year = get_last_year(conn, "nass_pasture_condition", "year")
        record_fetch_meta(conn, "nass_pasture_condition", last_date=str(last_year) if last_year else None)
    except Exception as exc:
        logger.debug("NASS Pasture Condition: failed to record fetch meta: %s", exc)

    conn.close()
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


async def _fetch_pasture_condition(session: aiohttp.ClientSession, conn: sqlite3.Connection, api_key: str,
                                   full_refresh: bool = False) -> int:
    """拉取牧草状况数据（每周各州牧草优良率）。

    NASS API: commodity_desc=PASTURELAND, statisticcat_desc=CONDITION,
    freq_desc=WEEKLY.

    Returns:
        插入行数
    """
    total_count = 0

    # 增量：查询已有最新年份，跳过已存在的年份（保留最后一年以获取新周数据）
    start_year: int = 2016
    if not full_refresh:
        try:
            last_year = get_last_year(conn, "nass_pasture_condition", "year")
            if last_year is not None and last_year > start_year:
                start_year = last_year
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )

    for year in range(start_year, 2027):
        params = {
            "key": api_key,
            "commodity_desc": "PASTURELAND",
            "statisticcat_desc": "CONDITION",
            "year": str(year),
            "freq_desc": "WEEKLY",
            "format": "JSON",
        }

        try:
            async with session.get(NASS_API_BASE, params=params) as resp:
                if resp.status != 200:
                    logger.warning("NASS Pasture Condition %d: HTTP %d", year, resp.status)
                    continue
                data = await resp.json()
                results = data.get("data", [])

            count = 0
            for row in results:
                if not isinstance(row, dict):
                    continue
                state = row.get("state_alpha", "")
                if not state:
                    continue

                week = row.get("week_ending", "")
                condition_class = row.get("unit_desc", "")
                value_str = row.get("Value", "")

                if not week or not condition_class:
                    continue

                try:
                    value = float(str(value_str).replace(",", ""))
                except (ValueError, TypeError):
                    continue

                # 从 short_desc 提取 data_type 描述
                short_desc = row.get("short_desc", "")
                data_type = _extract_pasture_condition_type(short_desc)

                conn.execute(
                    """
                    INSERT INTO nass_pasture_condition
                    (state_code, state_name, week_ending, condition_class, condition_pct, year, data_type)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(state_code, week_ending, condition_class) DO UPDATE SET
                        condition_pct=excluded.condition_pct,
                        state_name=excluded.state_name,
                        year=excluded.year,
                        data_type=excluded.data_type,
                        inserted_at=datetime('now')
                    """,
                    (
                        state,
                        PASTURE_STATES.get(state, ""),
                        week,
                        condition_class,
                        value,
                        year,
                        data_type,
                    ),
                )
                count += 1

            conn.commit()
            total_count += count
            logger.info("NASS Pasture Condition %d: %d rows", year, count)

        except Exception as exc:
            logger.warning("NASS Pasture Condition %d: %s", year, exc)
            continue

    return total_count


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _extract_pasture_condition_type(short_desc: str) -> str:
    """从 short_desc 提取牧草状况分类描述。

    格式: "PASTURELAND - CONDITION, MEASURED IN PCT FAIR" → "FAIR"
    格式: "PASTURELAND - CONDITION, MEASURED IN PCT GOOD" → "GOOD"
    """
    import re

    match = re.search(r"MEASURED IN PCT (.+)$", short_desc, re.IGNORECASE)
    if match:
        return match.group(1).strip().upper()
    return ""


def _extract_crop_stage(short_desc: str) -> str:
    """从 short_desc 提取作物生长阶段。

    格式: "CORN - PROGRESS, MEASURED IN PCT PLANTED" → "PLANTED"
    格式: "SOYBEANS - PROGRESS, MEASURED IN PCT EMERGED" → "EMERGED"
    """
    import re

    match = re.search(r"MEASURED IN PCT (.+)$", short_desc, re.IGNORECASE)
    if match:
        return match.group(1).strip().upper()
    return ""
