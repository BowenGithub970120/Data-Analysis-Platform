"""NASS 牧场状态 + 玉米种植进度采集适配器。

数据来源：USDA NASS Quick Stats API
API Key：已有 USDA_NASS_API_KEY (环境变量/配置)
频率：周度

采集内容：
  - Pasture & Range Condition (每周各州牧场状态 Very Poor→Excellent)
  - Crop Progress: Corn (每周各州玉米种植/出苗/优良率)
  - Crop Progress: Soybeans (每周各州大豆种植/出苗/优良率)

输出表：cattle_climate.db / nass_pasture_condition, nass_crop_progress
"""

from __future__ import annotations

import logging
import os
import sqlite3

import requests

logger = logging.getLogger(__name__)

SOURCE = "nass_pasture_crop"

NASS_API_BASE = "https://quickstats.nass.usda.gov/api/api_GET/"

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

    # 拉取牧场状态
    try:
        _fetch_pasture_condition(conn, api_key, total_inserted)
    except Exception as exc:
        logger.error("NASS Pasture: %s", exc)
        total_errors += 1

    # 拉取玉米作物进度
    try:
        _fetch_crop_progress(conn, api_key, "CORN", total_inserted)
    except Exception as exc:
        logger.error("NASS Corn Progress: %s", exc)
        total_errors += 1

    # 拉取大豆作物进度
    try:
        _fetch_crop_progress(conn, api_key, "SOYBEANS", total_inserted)
    except Exception as exc:
        logger.error("NASS Soy Progress: %s", exc)
        total_errors += 1

    conn.close()
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


def _fetch_pasture_condition(conn, api_key: str, total_inserted: int):
    """拉取2016至今各州牧场状态。"""
    for year in range(2016, 2027):
        params = {
            "key": api_key,
            "commodity_desc": "PASTURE & RANGE",
            "statisticcat_desc": "CONDITION",
            "year": str(year),
            "freq_desc": "WEEKLY",
            "format": "JSON",
        }

        try:
            resp = requests.get(NASS_API_BASE, params=params, timeout=30)
            if resp.status_code != 200:
                logger.warning("NASS Pasture %d: HTTP %d", year, resp.status_code)
                continue

            data = resp.json().get("data", [])
            count = 0
            for row in data:
                state = row.get("state_alpha", "") if isinstance(row, dict) else ""
                if not state or state == "":
                    state = row.get("state_name", "") if isinstance(row, dict) else ""
                    if state in PASTURE_STATES:
                        state = [k for k, v in PASTURE_STATES.items() if v == state][0]
                    else:
                        continue

                condition = row.get("class_desc", "") if isinstance(row, dict) else ""
                week = row.get("week_ending", "") if isinstance(row, dict) else ""
                value = row.get("Value", "") if isinstance(row, dict) else ""

                if not condition or not week:
                    continue

                try:
                    value = float(str(value).replace(",", ""))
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
            total_count = count
            logger.info("NASS Pasture %d: %d rows", year, total_count)

        except Exception as exc:
            logger.warning("NASS Pasture %d: %s", year, exc)
            continue


def _fetch_crop_progress(conn, api_key: str, commodity: str, total_inserted: int):
    """拉取作物进度（种植/出苗/优良率）。"""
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
            resp = requests.get(NASS_API_BASE, params=params, timeout=30)
            if resp.status_code != 200:
                continue

            data = resp.json().get("data", [])
            count = 0
            for row in data:
                if not isinstance(row, dict):
                    continue
                state = row.get("state_alpha", "")
                if not state:
                    continue
                stage = row.get("class_desc", "")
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
            logger.info("NASS %s Progress %d: %d rows", commodity, year, count)

        except Exception as exc:
            logger.warning("NASS %s Progress %d: %s", commodity, year, exc)
            continue
