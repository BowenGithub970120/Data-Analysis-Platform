"""NCEI PDSI 牧区干旱指数采集适配器。

数据来源：NCEI Climate at a Glance API
API：https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series
采集方式：HTTP API → JSON → 解析 → 写入 cattle_climate.db

注意：PDSI仅覆盖美国本土各州。8个牧区中只有 us_central 能直接使用。
其他7个牧区用 Open-Meteo 降水/气温偏离度作为干旱替代指标（由 pasture_weather_adapter 处理）。

输出表：cattle_climate.db / us_pdsi_state
  state, year, month, pdsi

覆盖范围：美国18个主要养牛州
  TX(德克萨斯), NE(内布拉斯加), KS(堪萨斯), OK(俄克拉荷马),
  MO(密苏里), IA(爱荷华), SD(南达科他), MT(蒙大拿),
  CO(科罗拉多), WY(怀俄明), ND(北达科他), MN(明尼苏达),
  AR(阿肯色), LA(路易斯安那), MS(密西西比), AL(阿拉巴马),
  FL(佛罗里达), GA(佐治亚)
"""

from __future__ import annotations

import logging
import re
import sqlite3

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "pasture_pdsi"
TIMEOUT = 30

# 美国18个主要养牛州的FIPS代码
# NCEI CAG API 使用 3位 state ID（不是FIPS，是字母排序后的序号）
# 但 NCEI 的 statewide/time-series API 使用 state 参数为 2字母缩写
US_CATTLE_STATES = [
    {"code": "TX", "name": "Texas"},
    {"code": "NE", "name": "Nebraska"},
    {"code": "KS", "name": "Kansas"},
    {"code": "OK", "name": "Oklahoma"},
    {"code": "MO", "name": "Missouri"},
    {"code": "IA", "name": "Iowa"},
    {"code": "SD", "name": "South Dakota"},
    {"code": "MT", "name": "Montana"},
    {"code": "CO", "name": "Colorado"},
    {"code": "WY", "name": "Wyoming"},
    {"code": "ND", "name": "North Dakota"},
    {"code": "MN", "name": "Minnesota"},
    {"code": "AR", "name": "Arkansas"},
    {"code": "LA", "name": "Louisiana"},
    {"code": "MS", "name": "Mississippi"},
    {"code": "AL", "name": "Alabama"},
    {"code": "FL", "name": "Florida"},
    {"code": "GA", "name": "Georgia"},
]

# NCEI CAG API base URL
# 格式: https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series
# 参数: state=TX&pid=pdsi&ts=1&mo=1&em=12&yr=1895&ey=2026
API_BASE = "https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series"


async def fetch_pasture_pdsi(source_db_path: str) -> dict:
    """从 NCEI 下载美国各州PDSI数据并写入源 DB。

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
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    timeout = aiohttp.ClientTimeout(total=TIMEOUT)

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for state in US_CATTLE_STATES:
                state_code = state["code"]
                state_name = state["name"]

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
                    logger.info("PDSI: fetching %s (%s)", state_code, state_name)

                    # NCEI CAG API 返回 JSON
                    params = {
                        "state": state_code,
                        "pid": "pdsi",
                        "ts": "1",  # 月度
                        "mo": "1",
                        "em": "12",
                        "yr": str(start_year),
                        "ey": "2026",
                        "output": "json",
                    }

                    async with session.get(API_BASE, params=params) as resp:
                        if resp.status != 200:
                            logger.warning("PDSI %s: HTTP %d", state_code, resp.status)
                            total_errors += 1
                            continue

                        text = await resp.text()

                    # NCEI 返回的可能是 HTML 或 JSON，需要解析
                    # 尝试 JSON 解析
                    import json

                    try:
                        data = json.loads(text)
                    except json.JSONDecodeError:
                        # 可能是旧版 HTML 页面，需要用正则提取数据
                        logger.warning(
                            "PDSI %s: response is not JSON (likely HTML), trying regex extraction",
                            state_code,
                        )
                        count = _parse_pdsi_html(text, conn, state_code, state_name)
                        if count == 0:
                            total_skipped += 1
                            continue
                        total_inserted += count
                        continue

                    # JSON 格式解析
                    count = _parse_pdsi_json(data, conn, state_code, state_name)
                    conn.commit()
                    total_inserted += count
                    logger.info("PDSI %s: %d rows", state_code, count)

                except Exception as exc:
                    logger.error("PDSI %s: %s", state_code, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info(
        "PDSI fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _parse_pdsi_json(data: dict, conn: sqlite3.Connection, state_code: str, state_name: str) -> int:
    """解析 NCEI CAG JSON 格式的 PDSI 数据。"""
    count = 0
    # NCEI CAG JSON 格式: {"data": [{"date": "189501", "value": "-0.3"}, ...]}
    # 或类似结构
    series = data.get("data", data.get("series", []))
    if isinstance(series, list):
        for item in series:
            date_str = str(item.get("date", ""))
            value = item.get("value")
            if not date_str or value is None:
                continue
            # date 格式: "189501" → year=1895, month=1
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
        # 另一种格式: {"189501": "-0.3", "189502": "0.1", ...}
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
    """从 NCEI CAG HTML 页面中提取 PDSI 数据（回退方案）。"""
    count = 0
    # NCEI HTML 中的数据通常在 <script> 标签里有 JSON
    # 或在表格行中有年月和值
    # 尝试提取 JSON 数据块
    json_match = re.search(r"var\s+data\s*=\s*(\[.*?\]);", text, re.DOTALL)
    if json_match:
        try:
            import json

            data = json.loads(json_match.group(1))
            count = _parse_pdsi_json({"data": data}, conn, state_code, state_name)
        except Exception:
            pass

    if count == 0:
        logger.warning(
            "PDSI %s: could not extract data from HTML response. NCEI API may have changed format.",
            state_code,
        )
    return count
