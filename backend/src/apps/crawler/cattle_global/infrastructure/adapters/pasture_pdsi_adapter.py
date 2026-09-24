"""NCEI PDSI 牧区干旱指数采集适配器。

数据来源：NCDC Climate at a Glance (CAG) API
API：https://www.ncdc.noaa.gov/cag/statewide/time-series/{cag_code}-pdsi-all-1-1895-2026.json
采集方式：HTTP API → JSON → 解析 → 写入 cattle_climate.db

注意：PDSI仅覆盖美国本土各州。8个牧区中只有 us_central 能直接使用。
其他7个牧区用 Open-Meteo 降水/气温偏离度作为干旱替代指标（由 pasture_weather_adapter 处理）。

输出表：cattle_climate.db / us_pdsi_state
  state, year, month, pdsi

覆盖范围：美国15个主要养牛州
  TX(德克萨斯), OK(俄克拉荷马), MO(密苏里), NE(内布拉斯加),
  SD(南达科他), KS(堪萨斯), MT(蒙大拿), KY(肯塔基),
  FL(佛罗里达), ND(北达科他), AR(阿肯色), TN(田纳西),
  IA(爱荷华), CO(科罗拉多), WY(怀俄明)

NCDC CAG 州代码：按州名字母顺序排列
  01=Alabama, ..., 48=Wyoming
"""

from __future__ import annotations

import json as _json
import logging
import re
import sqlite3
from datetime import datetime

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "pasture_pdsi"
TIMEOUT = 30

# ━━━ NCDC CAG 州代码映射（按字母顺序）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# NCDC CAG API 使用数字代码，按州名字母顺序排列
# 01=Alabama, 02=Arizona, ..., 48=Wyoming

_CAG_STATE_CODES: dict[str, str] = {
    "AL": "01",
    "AZ": "02",
    "AR": "03",
    "CA": "04",
    "CO": "05",
    "CT": "06",
    "DE": "07",
    "FL": "08",
    "GA": "09",
    "ID": "10",
    "IL": "11",
    "IN": "12",
    "IA": "13",
    "KS": "14",
    "KY": "15",
    "LA": "16",
    "ME": "17",
    "MD": "18",
    "MA": "19",
    "MI": "20",
    "MN": "21",
    "MS": "22",
    "MO": "23",
    "MT": "24",
    "NE": "25",
    "NV": "26",
    "NH": "27",
    "NJ": "28",
    "NM": "29",
    "NY": "30",
    "NC": "31",
    "ND": "32",
    "OH": "33",
    "OK": "34",
    "OR": "35",
    "PA": "36",
    "RI": "37",
    "SC": "38",
    "SD": "39",
    "TN": "40",
    "TX": "41",
    "UT": "42",
    "VT": "43",
    "VA": "44",
    "WA": "45",
    "WV": "46",
    "WI": "47",
    "WY": "48",
}

# 美国15个主要养牛州（统一列表，与前端/USDA NASS 州保持一致）
US_CATTLE_STATES: list[dict[str, str]] = [
    {"code": "TX", "name": "Texas"},
    {"code": "OK", "name": "Oklahoma"},
    {"code": "MO", "name": "Missouri"},
    {"code": "NE", "name": "Nebraska"},
    {"code": "SD", "name": "South Dakota"},
    {"code": "KS", "name": "Kansas"},
    {"code": "MT", "name": "Montana"},
    {"code": "KY", "name": "Kentucky"},
    {"code": "FL", "name": "Florida"},
    {"code": "ND", "name": "North Dakota"},
    {"code": "AR", "name": "Arkansas"},
    {"code": "TN", "name": "Tennessee"},
    {"code": "IA", "name": "Iowa"},
    {"code": "CO", "name": "Colorado"},
    {"code": "WY", "name": "Wyoming"},
]

# NCDC CAG API base URL（v1 JSON API）
# 格式: https://www.ncdc.noaa.gov/cag/statewide/time-series/{cag_code}-pdsi-all-{start_month}-{start_year}-{end_year}.json
API_BASE = "https://www.ncdc.noaa.gov/cag/statewide/time-series"


async def fetch_pasture_pdsi(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 NCDC CAG 下载美国各州PDSI数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS us_pdsi_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            state_code TEXT NOT NULL,
            state_name TEXT,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            pdsi REAL,
            UNIQUE(state_code, year, month)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("PDSI: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()

    # 增量检查：最小间隔内已调用则跳过（full_refresh 时跳过此检查）
    if not full_refresh and should_skip_api_call(conn, SOURCE, min_interval_hours=6):
        logger.info("PDSI: skipped (recently fetched within 6h)")
        try:
            row_count = conn.execute("SELECT COUNT(*) FROM us_pdsi_state").fetchone()[0]
            record_fetch_meta(conn, SOURCE, row_count=row_count)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        conn.close()
        return {"inserted": 0, "skipped": 1, "errors": 0}

    timeout = aiohttp.ClientTimeout(total=TIMEOUT)

    try:
        async with guarded_session(timeout=timeout) as session:
            for state in US_CATTLE_STATES:
                state_code = state["code"]
                state_name = state["name"]

                # 获取 CAG 数字代码
                cag_code = _CAG_STATE_CODES.get(state_code)
                if cag_code is None:
                    logger.warning("PDSI: unknown state code %s, skipping", state_code)
                    total_errors += 1
                    continue

                # 增量检查
                cur = conn.execute(
                    "SELECT MAX(year), MAX(month) FROM us_pdsi_state WHERE state_code=?",
                    (state_code,),
                )
                last = cur.fetchone()
                start_year = 1895
                if last and last[0]:
                    start_year = last[0]

                try:
                    logger.info("PDSI: fetching %s (%s) via CAG code %s", state_code, state_name, cag_code)

                    # NCDC CAG API URL 格式：
                    # /statewide/time-series/{cag_code}-pdsi-all-{start_month}-{start_year}-{end_year}.json
                    #
                    # 2026-09-14 修复：CAG 代码在 URL 中**不能补零**——
                    # 实测 "08-pdsi-all-1-1895-2026.json"（FL）返回 HTTP 404，
                    # 而 "8-pdsi-all-1-1895-2026.json" 返回 200。故序号 <10 的州
                    # （AL/AZ/AR/CO/FL/GA/ID...）此前全部 404（本轮 FL/AR/CO 3 errors）。
                    url = f"{API_BASE}/{int(cag_code)}-pdsi-all-1-{start_year}-{datetime.now().year}.json"

                    async with session.get(url) as resp:
                        if resp.status != 200:
                            logger.warning("PDSI %s: HTTP %d", state_code, resp.status)
                            total_errors += 1
                            continue

                        text = await resp.text()

                    # 解析 JSON
                    try:
                        data = _json.loads(text)
                    except _json.JSONDecodeError:
                        logger.warning(
                            "PDSI %s: response is not JSON, trying regex extraction",
                            state_code,
                        )
                        count = _parse_pdsi_html(text, conn, state_code, state_name)
                        if count == 0:
                            total_skipped += 1
                            continue
                        total_inserted += count
                        continue

                    # NCDC CAG JSON 格式: {"description": {...}, "data": {"189501": {"value": 0.32}, ...}}
                    count = _parse_pdsi_cag_json(data, conn, state_code, state_name)
                    conn.commit()
                    total_inserted += count
                    logger.info("PDSI %s: %d rows", state_code, count)

                except Exception as exc:
                    logger.error("PDSI %s: %s", state_code, exc)
                    total_errors += 1

    finally:
        # 记录获取元数据
        try:
            cur = conn.execute("SELECT year, month FROM us_pdsi_state ORDER BY year DESC, month DESC LIMIT 1")
            row = cur.fetchone()
            last_date_str = f"{row[0]}-{row[1]:02d}" if row else None
            row_count = conn.execute("SELECT COUNT(*) FROM us_pdsi_state").fetchone()[0]
            record_fetch_meta(conn, SOURCE, last_date=last_date_str, row_count=row_count)
        except Exception:
            logger.debug("PDSI: failed to record fetch meta", exc_info=True)
        conn.close()

    logger.info(
        "PDSI fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _parse_pdsi_cag_json(data: dict, conn: sqlite3.Connection, state_code: str, state_name: str) -> int:
    """解析 NCDC CAG JSON 格式的 PDSI 数据。

    NCDC CAG API 返回格式:
    {
        "description": {"title": "Texas Palmer Drought Severity Index (PDSI)"},
        "data": {
            "189501": {"value": 0.32},
            "189502": {"value": 0.95},
            ...
        }
    }
    """
    count = 0
    series = data.get("data", {})
    if not isinstance(series, dict):
        logger.warning("PDSI %s: unexpected data format: %s", state_code, type(series))
        return 0

    for date_str, item in series.items():
        if not isinstance(item, dict):
            continue
        value = item.get("value")
        if value is None:
            continue

        date_str = str(date_str)
        if len(date_str) < 6:
            continue

        try:
            year = int(date_str[:4])
            month = int(date_str[4:6])
        except (ValueError, IndexError):
            continue

        if not (1 <= month <= 12):
            continue

        try:
            pdsi = float(value)
        except (ValueError, TypeError):
            continue

        conn.execute(
            """
            INSERT INTO us_pdsi_state (state_code, state_name, year, month, pdsi)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(state_code, year, month) DO UPDATE SET
                pdsi=excluded.pdsi,
                state_name=excluded.state_name
            """,
            (state_code, state_name, year, month, pdsi),
        )
        count += 1

    return count


def _parse_pdsi_json(data: dict, conn: sqlite3.Connection, state_code: str, state_name: str) -> int:
    """解析旧版 NCEI CAG JSON 格式（保留兼容）。"""
    count = 0
    series = data.get("data", data.get("series", []))
    if isinstance(series, list):
        for item in series:
            date_str = str(item.get("date", ""))
            value = item.get("value")
            if not date_str or value is None:
                continue
            if len(date_str) >= 6:
                year = int(date_str[:4])
                month = int(date_str[4:6])
                if 1 <= month <= 12:
                    pdsi = float(value)
                    conn.execute(
                        """
                        INSERT INTO us_pdsi_state (state_code, state_name, year, month, pdsi)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(state_code, year, month) DO UPDATE SET
                            pdsi=excluded.pdsi,
                            state_name=excluded.state_name
                        """,
                        (state_code, state_name, year, month, pdsi),
                    )
                    count += 1
    elif isinstance(series, dict):
        for date_str, value in series.items():
            if not value or value == "-99.9" or value == "M":
                continue
            date_str = str(date_str)
            if len(date_str) >= 6:
                year = int(date_str[:4])
                month = int(date_str[4:6])
                if 1 <= month <= 12:
                    try:
                        pdsi = float(value)
                    except (ValueError, TypeError):
                        continue
                    conn.execute(
                        """
                        INSERT INTO us_pdsi_state (state_code, state_name, year, month, pdsi)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(state_code, year, month) DO UPDATE SET
                            pdsi=excluded.pdsi,
                            state_name=excluded.state_name
                        """,
                        (state_code, state_name, year, month, pdsi),
                    )
                    count += 1
    return count


def _parse_pdsi_html(text: str, conn: sqlite3.Connection, state_code: str, state_name: str) -> int:
    """从 HTML 页面中提取 PDSI 数据（回退方案）。"""
    count = 0
    json_match = re.search(r"var\s+data\s*=\s*(\[.*?\]);", text, re.DOTALL)
    if json_match:
        try:
            data = _json.loads(json_match.group(1))
            count = _parse_pdsi_json({"data": data}, conn, state_code, state_name)
        except Exception:
            logger.exception("Unexpected error in pasture_pdsi_adapter")

            pass

    if count == 0:
        logger.warning(
            "PDSI %s: could not extract data from HTML response. NCDC CAG API may have changed format.",
            state_code,
        )
    return count
