"""Open-Meteo ERA5 牧区气象采集适配器。

数据来源：Open-Meteo Archive API (ERA5)
API：https://archive-api.open-meteo.com/v1/era5
采集方式：HTTP API → JSON → 月聚合 → 写入 cattle_climate.db

8个牧区中心点坐标：
  brazil_cerrado(-15,-53), argentina_pampas(-34,-60),
  australia_qld(-22,145), australia_nsw(-32,147),
  us_central(37,-98), uruguay(-33,-56),
  paraguay(-23,-58), europe_france(47,5)

输出表：
  pasture_weather_daily: region, date, temp_mean, precip_sum, humidity_mean
  pasture_weather_monthly: region, year, month, temp_mean, precip_sum, humidity_mean, thi_days_gt72
  pasture_drought_index: region, year, month, precip_anomaly, temp_anomaly, drought_score

日配额：Open-Meteo 120次/日，8区域×1次=8次/日
"""

from __future__ import annotations

import logging
import math
import sqlite3

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    date_offset,
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
    today_str,
)

logger = logging.getLogger(__name__)

SOURCE = "pasture_weather"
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

API_URL = "https://archive-api.open-meteo.com/v1/era5"


async def fetch_pasture_weather(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Open-Meteo 下载牧区气象数据并写入源 DB。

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

    _ensure_tables(conn)

    # 增量检查：最小间隔内已调用则跳过（full_refresh 时跳过此检查）
    if not full_refresh and should_skip_api_call(conn, SOURCE, min_interval_hours=6):
        logger.info("Pasture weather: skipped (recently fetched within 6h)")
        try:
            row_count = conn.execute("SELECT COUNT(*) FROM pasture_weather_daily").fetchone()[0]
            record_fetch_meta(conn, SOURCE, row_count=row_count)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )
        conn.close()
        return {"inserted": 0, "skipped": 1, "errors": 0}

    timeout = aiohttp.ClientTimeout(total=TIMEOUT)

    try:
        async with guarded_session(timeout=timeout) as session:
            for region in PASTURE_REGIONS:
                region_name = region["name"]

                # 增量：检查最后日期（full_refresh 时从头开始）
                if full_refresh:
                    last_date = None
                else:
                    last_date = get_last_date(
                        conn, "pasture_weather_daily", "date",
                        where_clause="region=?", where_params=(region_name,),
                    )

                today = today_str()

                # 如果数据已是最新，跳过此区域
                if last_date and not full_refresh and last_date >= today:
                    logger.info(
                        "Pasture weather %s: already up to date (last=%s), skipping",
                        region_name,
                        last_date,
                    )
                    total_skipped += 1
                    continue

                # 默认从1980年开始，增量则从最后日期回退3天开始
                if last_date and not full_refresh:
                    start_date = date_offset(last_date, -3)
                else:
                    start_date = "1980-01-01"

                try:
                    logger.info(
                        "Pasture weather: fetching %s (%s) %s~%s",
                        region_name,
                        f"{region['lat']},{region['lon']}",
                        start_date,
                        today,
                    )

                    params = {
                        "latitude": region["lat"],
                        "longitude": region["lon"],
                        "start_date": start_date,
                        "end_date": today,
                        "daily": "temperature_2m_mean,precipitation_sum,relative_humidity_2m_mean",
                        "timezone": "auto",
                    }

                    async with session.get(API_URL, params=params) as resp:
                        if resp.status != 200:
                            logger.warning("Pasture weather %s: HTTP %d", region_name, resp.status)
                            total_errors += 1
                            continue

                        data = await resp.json()

                    daily = data.get("daily", {})
                    dates = daily.get("time", [])
                    temps = daily.get("temperature_2m_mean", [])
                    precips = daily.get("precipitation_sum", [])
                    humidity = daily.get("relative_humidity_2m_mean", [])

                    if not dates:
                        logger.warning("Pasture weather %s: no data", region_name)
                        total_skipped += 1
                        continue

                    # 写入日度数据
                    daily_count = 0
                    monthly_agg: dict[str, list] = {}

                    for i, date_str in enumerate(dates):
                        temp = temps[i] if i < len(temps) else None
                        precip = precips[i] if i < len(precips) else None
                        hum = humidity[i] if i < len(humidity) else None

                        if temp is None and precip is None:
                            continue

                        conn.execute(
                            """
                            INSERT INTO pasture_weather_daily (region, date, temp_mean, precip_sum, humidity_mean)
                            VALUES (?, ?, ?, ?, ?)
                            ON CONFLICT(region, date) DO UPDATE SET
                                temp_mean=excluded.temp_mean,
                                precip_sum=excluded.precip_sum,
                                humidity_mean=excluded.humidity_mean
                            """,
                            (region_name, date_str, temp, precip, hum),
                        )
                        daily_count += 1

                        # 月度聚合
                        year_month = date_str[:7]
                        if year_month not in monthly_agg:
                            monthly_agg[year_month] = []
                        monthly_agg[year_month].append(
                            {
                                "temp": temp,
                                "precip": precip,
                                "humidity": hum,
                            }
                        )

                    # 计算月度聚合
                    monthly_count = 0
                    for ym, days in monthly_agg.items():
                        year = int(ym[:4])
                        month = int(ym[5:7])

                        valid_temps = [d["temp"] for d in days if d["temp"] is not None]
                        valid_precips = [d["precip"] for d in days if d["precip"] is not None]
                        valid_hums = [d["humidity"] for d in days if d["humidity"] is not None]

                        if not valid_temps and not valid_precips:
                            continue

                        temp_mean = sum(valid_temps) / len(valid_temps) if valid_temps else None
                        precip_sum = sum(valid_precips) if valid_precips else None
                        humidity_mean = sum(valid_hums) / len(valid_hums) if valid_hums else None

                        # 热应激天数 (THI > 72)
                        thi_days = 0
                        if temp_mean is not None and humidity_mean is not None:
                            thi = _calculate_thi(temp_mean, humidity_mean)
                            if thi > 72:
                                thi_days = len(valid_temps)

                        conn.execute(
                            """
                            INSERT INTO pasture_weather_monthly
                            (region, year, month, temp_mean, precip_sum, humidity_mean, thi_days_gt72)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(region, year, month) DO UPDATE SET
                                temp_mean=excluded.temp_mean,
                                precip_sum=excluded.precip_sum,
                                humidity_mean=excluded.humidity_mean,
                                thi_days_gt72=excluded.thi_days_gt72
                            """,
                            (region_name, year, month, temp_mean, precip_sum, humidity_mean, thi_days),
                        )
                        monthly_count += 1

                    conn.commit()
                    total_inserted += daily_count
                    logger.info(
                        "Pasture weather %s: %d daily + %d monthly rows",
                        region_name,
                        daily_count,
                        monthly_count,
                    )

                except Exception as exc:
                    logger.error("Pasture weather %s: %s", region_name, exc)
                    total_errors += 1

    finally:
        # 记录获取元数据
        try:
            new_last_date = get_last_date(conn, "pasture_weather_daily", "date")
            row_count = conn.execute("SELECT COUNT(*) FROM pasture_weather_daily").fetchone()[0]
            record_fetch_meta(conn, SOURCE, last_date=new_last_date, row_count=row_count)
        except Exception:
            logger.debug("Pasture weather: failed to record fetch meta", exc_info=True)
        conn.close()

    logger.info(
        "Pasture weather fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _calculate_thi(temp_c: float, humidity: float) -> float:
    """计算温度湿度指数(THI)。

    THI = T + 0.36 × Td + 41.2
    T = 温度(℃), Td = 露点温度(℃)

    露点温度用 Magnus 公式计算：
    α = (a×T)/(b+T) + ln(RH/100)
    Td = (b×α)/(a-α)
    a = 17.27, b = 237.7
    """
    a = 17.27
    b = 237.7
    if humidity <= 0:
        humidity = 0.01
    alpha = (a * temp_c) / (b + temp_c) + math.log(humidity / 100)
    td = (b * alpha) / (a - alpha)
    return temp_c + 0.36 * td + 41.2


def _ensure_tables(conn: sqlite3.Connection) -> None:
    """确保牧区气象表存在。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pasture_weather_daily (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            date TEXT NOT NULL,
            temp_mean REAL,
            precip_sum REAL,
            humidity_mean REAL,
            UNIQUE(region, date)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pasture_weather_monthly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            temp_mean REAL,
            precip_sum REAL,
            humidity_mean REAL,
            thi_days_gt72 INTEGER DEFAULT 0,
            UNIQUE(region, year, month)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pasture_drought_index (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            precip_anomaly REAL,
            temp_anomaly REAL,
            drought_score REAL,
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
            logger.info("PastureWeather: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()
