"""NASS 牧场状态 + 玉米种植进度采集适配器。

数据来源：USDA NASS Quick Stats API
API Key：已有 USDA_NASS_API_KEY (环境变量/配置)
频率：周度

采集内容：
  - Pasture & Range Condition (每周各州牧场状态 Very Poor→Excellent)
  - Crop Progress: Corn (每周各州玉米种植/出苗/优良率)
  - Crop Progress: Soybeans (每周各州大豆种植/出苗/优良率)

输出表：cattle_climate.db / nass_pasture_condition, nass_crop_progress

2026-07-15 修复：
- 将同步 requests 改为 aiohttp（原 async 函数内调用同步 requests.get 导致阻塞）
- 修复 NASS API URL（移除末尾多余斜杠）
- 修复 total_inserted 按值传递问题（改为返回值累加）
- 添加 _load_env() 确保 API key 已加载
- 增加超时时间应对 NASS API 响应慢的问题
- commodity_desc 修复: "PASTURE & RANGE" → "PASTURELAND"（NASS API 2025 改名）
- condition 提取修复: class_desc 不存在，改为从 short_desc 提取等级
  （如 "PASTURELAND - CONDITION, MEASURED IN PCT EXCELLENT" → "EXCELLENT"）
- 过滤仅取 statisticcat_desc == "CONDITION"（排除 5 YEAR AVG / PREVIOUS YEAR）
"""

from __future__ import annotations

import logging
import os
import sqlite3

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "nass_pasture_crop"

NASS_API_BASE = "https://quickstats.nass.usda.gov/api/api_GET"

# 各州的FIPS代码（主要牧牛州优先）
PASTURE_STATES = {
    "TX": "Texas",
    "NE": "Nebraska",
    "KS": "Kansas",
    "OK": "Oklahoma",
    "MO": "Missouri",
    "IA": "Iowa",
    "SD": "South Dakota",
    "MT": "Montana",
    "CO": "Colorado",
    "WY": "Wyoming",
    "ND": "North Dakota",
    "MN": "Minnesota",
    "AR": "Arkansas",
    "LA": "Louisiana",
    "MS": "Mississippi",
    "AL": "Alabama",
    "FL": "Florida",
    "GA": "Georgia",
    "WI": "Wisconsin",
    "IL": "Illinois",
    "IN": "Indiana",
    "OH": "Ohio",
    "KY": "Kentucky",
    "TN": "Tennessee",
}


async def fetch_nass_pasture_crop(source_db_path: str) -> dict:
    """从Quick Stats拉取牧场状态和作物进度数据。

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
        logger.error("NASS Pasture: USDA_NASS_API_KEY not set")
        return {"inserted": 0, "skipped": 0, "errors": 1}

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")

    # 建表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nass_pasture_condition (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            state_code TEXT NOT NULL,
            state_name TEXT,
            year INTEGER NOT NULL,
            week_ending TEXT NOT NULL,
            condition_class TEXT NOT NULL,
            value REAL,
            UNIQUE(state_code, year, week_ending, condition_class)
        )
    """)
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

    timeout = aiohttp.ClientTimeout(total=300, connect=30)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0)"}

    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        # 拉取牧场状态
        try:
            inserted = await _fetch_pasture_condition(session, conn, api_key)
            total_inserted += inserted
        except Exception as exc:
            logger.error("NASS Pasture: %s", exc)
            total_errors += 1

        # 拉取玉米作物进度
        try:
            inserted = await _fetch_crop_progress(session, conn, api_key, "CORN")
            total_inserted += inserted
        except Exception as exc:
            logger.error("NASS Corn Progress: %s", exc)
            total_errors += 1

        # 拉取大豆作物进度
        try:
            inserted = await _fetch_crop_progress(session, conn, api_key, "SOYBEANS")
            total_inserted += inserted
        except Exception as exc:
            logger.error("NASS Soy Progress: %s", exc)
            total_errors += 1

    conn.close()
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


async def _fetch_pasture_condition(
    session: aiohttp.ClientSession, conn: sqlite3.Connection, api_key: str
) -> int:
    """拉取2016至今各州牧场状态。

    Returns:
        插入行数
    """
    total_count = 0
    for year in range(2016, 2027):
        # NASS API 2025: "PASTURE & RANGE" 改名为 "PASTURELAND"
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
                    logger.warning("NASS Pasture %d: HTTP %d", year, resp.status)
                    continue
                data = await resp.json()
                results = data.get("data", [])

            count = 0
            for row in results:
                if not isinstance(row, dict):
                    continue

                # 仅取 statisticcat_desc == "CONDITION"（排除 5 YEAR AVG / PREVIOUS YEAR）
                stat_cat = row.get("statisticcat_desc", "")
                if stat_cat != "CONDITION":
                    continue

                state = row.get("state_alpha", "")
                if not state:
                    state_name = row.get("state_name", "")
                    if state_name in PASTURE_STATES:
                        state = [k for k, v in PASTURE_STATES.items() if v == state_name][0]
                    else:
                        continue

                # NASS API 2025: class_desc 字段不存在，改为从 short_desc 提取等级
                # 格式: "PASTURELAND - CONDITION, MEASURED IN PCT EXCELLENT"
                short_desc = row.get("short_desc", "")
                condition = _extract_pasture_condition(short_desc)
                week = row.get("week_ending", "")
                value_str = row.get("Value", "")

                if not condition or not week:
                    continue

                try:
                    value = float(str(value_str).replace(",", ""))
                except (ValueError, TypeError):
                    continue

                conn.execute(
                    """
                    INSERT INTO nass_pasture_condition
                    (state_code, state_name, year, week_ending, condition_class, value)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(state_code, year, week_ending, condition_class) DO UPDATE SET
                        value=excluded.value, state_name=excluded.state_name
                    """,
                    (state, PASTURE_STATES.get(state, ""), year, week, condition, value),
                )
                count += 1

            conn.commit()
            total_count += count
            logger.info("NASS Pasture %d: %d rows", year, count)

        except Exception as exc:
            logger.warning("NASS Pasture %d: %s", year, exc)
            continue

    return total_count


async def _fetch_crop_progress(
    session: aiohttp.ClientSession, conn: sqlite3.Connection, api_key: str, commodity: str
) -> int:
    """拉取作物进度（种植/出苗/优良率）。

    NASS API 2025: class_desc 返回 "ALL CLASSES"，实际阶段信息在 short_desc 中。
    格式: "CORN - PROGRESS, MEASURED IN PCT PLANTED" → stage="PLANTED"

    Returns:
        插入行数
    """
    total_count = 0
    for year in range(2016, 2027):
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


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _extract_pasture_condition(short_desc: str) -> str:
    """从 short_desc 提取牧场状况等级。

    格式: "PASTURELAND - CONDITION, MEASURED IN PCT EXCELLENT" → "EXCELLENT"
    可能的等级: EXCELLENT, GOOD, FAIR, POOR, VERY POOR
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
