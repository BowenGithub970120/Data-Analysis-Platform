"""NASA POWER 牧区土壤湿度采集适配器。

数据来源：NASA POWER API (Prediction Of Worldwide Energy Resources)
API：https://power.larc.nasa.gov/api/temporal/monthly/point
采集方式：HTTP API → JSON → 写入 cattle_climate.db

实际采集参数（均为 NASA POWER 真实字段，非 NDVI）：
  GWETPROF : 剖面土壤湿度 Profile Soil Moisture (0-1, 比例)  → soil_moisture
  EVLAND   : 陆地蒸散 Evapotranspiration (mm/month)          → evapotranspiration
  T2M      : 2米气温 (℃)                                      → temp

8个牧区中心点坐标（与 pasture_weather 相同）
输出表：cattle_climate.db / pasture_soil_moisture
  region, year, month, soil_moisture, evapotranspiration, temp

注意：本表为真实土壤湿度/气象数据，命名 pasture_soil_moisture 以杜绝 NDVI 冒名
（ADR-003：数据库只保留从数据源获得的原始数据）。
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "pasture_soil_moisture"
TIMEOUT = 120

PASTURE_REGIONS = [
    {"name": "brazil_cerrado", "lat": -15, "lon": -53},
    {"name": "argentina_pampas", "lat": -34, "lon": -60},
    {"name": "australia_qld", "lat": -22, "lon": 145},
    {"name": "australia_nsw", "lat": -32, "lon": 147},
    {"name": "us_central", "lat": 37, "lon": -98},
    {"name": "uruguay", "lat": -33, "lon": -56},
    {"name": "paraguay", "lat": -23, "lon": -58},
    {"name": "europe_france", "lat": 47, "lon": 5},
]

# NASA POWER API base URL
API_URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"

# 请求参数：土壤湿度 + 蒸散 + 温度
PARAMETERS = "GWETPROF,EVLAND,T2M"


async def fetch_pasture_soil_moisture(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 NASA POWER 下载牧区植被代理数据并写入源 DB。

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
        CREATE TABLE IF NOT EXISTS pasture_soil_moisture (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            soil_moisture REAL,
            evapotranspiration REAL,
            temp REAL,
            UNIQUE(region, year, month)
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
            logger.info("SOIL_MOISTURE: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()

    # 增量检查：最小间隔内已调用则跳过（full_refresh 时跳过此检查）
    if not full_refresh and should_skip_api_call(conn, SOURCE, min_interval_hours=6):
        logger.info("SOIL_MOISTURE: skipped (recently fetched within 6h)")
        try:
            row_count = conn.execute("SELECT COUNT(*) FROM pasture_soil_moisture").fetchone()[0]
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
            for region in PASTURE_REGIONS:
                region_name = region["name"]

                # 增量检查（full_refresh 时从头开始）
                if full_refresh:
                    start_year = 1981
                else:
                    cur = conn.execute(
                        "SELECT MAX(year), MAX(month) FROM pasture_soil_moisture WHERE region=?",
                        (region_name,),
                    )
                    last = cur.fetchone()
                    start_year = 1981
                    if last and last[0]:
                        start_year = last[0]

                try:
                    logger.info(
                        "SOIL_MOISTURE: fetching %s (%s,%s) from %d",
                        region_name,
                        region["lat"],
                        region["lon"],
                        start_year,
                    )

                    # NASA POWER API 会自己返回可用数据范围（422 回退逻辑已处理超范围情况）
                    current_year = datetime.now().year
                    end_year = current_year

                    params = {
                        "parameters": PARAMETERS,
                        "community": "AG",
                        "longitude": str(region["lon"]),
                        "latitude": str(region["lat"]),
                        "start": str(start_year),
                        "end": str(end_year),
                        "format": "JSON",
                    }

                    async with session.get(API_URL, params=params) as resp:
                        # 422 → end_date out of range，尝试回退 end_year
                        if resp.status == 422:
                            fallback_end = end_year - 1
                            if fallback_end >= start_year:
                                logger.info(
                                    "SOIL_MOISTURE %s: HTTP 422, retrying with end=%d",
                                    region_name,
                                    fallback_end,
                                )
                                params["end"] = str(fallback_end)
                                resp = await session.get(API_URL, params=params)
                            else:
                                logger.warning(
                                    "SOIL_MOISTURE %s: HTTP 422, no valid end_year (start=%d, end=%d)",
                                    region_name,
                                    start_year,
                                    end_year,
                                )
                        if resp.status != 200:
                            logger.warning("SOIL_MOISTURE %s: HTTP %d", region_name, resp.status)
                            total_errors += 1
                            continue

                        data = await resp.json()

                    # 解析NASA POWER响应
                    # 格式: {"properties": {"parameter": {"GWETPROF": {"20140115": 0.35, ...}}}}
                    props = data.get("properties", {}).get("parameter", {})
                    gwetprof = props.get("GWETPROF", {})
                    evland = props.get("EVLAND", {})
                    t2m = props.get("T2M", {})

                    if not gwetprof:
                        logger.warning("SOIL_MOISTURE %s: no GWETPROF data", region_name)
                        total_skipped += 1
                        continue

                    count = 0
                    for date_key, value in gwetprof.items():
                        # NASA POWER月度格式: "202001" (YYYYMM, 6 chars)
                        if len(date_key) >= 6:
                            year = int(date_key[:4])
                            month = int(date_key[4:6])
                            if not (1 <= month <= 12):
                                continue

                            sm = float(value) if value != -999 else None
                            et = float(evland.get(date_key, -999)) if evland else None
                            if et == -999:
                                et = None
                            temp = float(t2m.get(date_key, -999)) if t2m else None
                            if temp == -999:
                                temp = None

                            if sm is None and et is None and temp is None:
                                continue

                            conn.execute(
                                """
                                INSERT INTO pasture_soil_moisture
                                (region, year, month, soil_moisture, evapotranspiration, temp)
                                VALUES (?, ?, ?, ?, ?, ?)
                                ON CONFLICT(region, year, month) DO UPDATE SET
                                    soil_moisture=excluded.soil_moisture,
                                    evapotranspiration=excluded.evapotranspiration,
                                    temp=excluded.temp
                                """,
                                (region_name, year, month, sm, et, temp),
                            )
                            count += 1

                    conn.commit()
                    total_inserted += count
                    logger.info("SOIL_MOISTURE %s: %d rows", region_name, count)

                except Exception as exc:
                    logger.error("SOIL_MOISTURE %s: %s", region_name, exc)
                    total_errors += 1

    finally:
        # 记录获取元数据
        try:
            cur = conn.execute("SELECT year, month FROM pasture_soil_moisture ORDER BY year DESC, month DESC LIMIT 1")
            row = cur.fetchone()
            last_date_str = f"{row[0]}-{row[1]:02d}" if row else None
            row_count = conn.execute("SELECT COUNT(*) FROM pasture_soil_moisture").fetchone()[0]
            record_fetch_meta(conn, SOURCE, last_date=last_date_str, row_count=row_count)
        except Exception:
            logger.debug("SOIL_MOISTURE: failed to record fetch meta", exc_info=True)
        conn.close()

    logger.info(
        "SOIL_MOISTURE fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}
