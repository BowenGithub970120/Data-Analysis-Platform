"""牧场气象125点采集适配器（Open-Meteo Forecast API）。

从 8 牧区扩展到 125 个关键牧场点位，覆盖：
- 巴西：25 点（Cerrado + Pantanal + 南部草原）
- 阿根廷：20 点（Pampas + Chaco + Patagonia）
- 澳大利亚：25 点（QLD + NSW + VIC + WA）
- 美国：25 点（Central Plains + Corn Belt + Southeast）
- 乌拉圭/巴拉圭：10 点
- 欧洲：10 点（法国 + 爱尔兰 + 德国）
- 新西兰：10 点

数据源：Open-Meteo Forecast API（免费，16天预报 + 历史）
采集方式：HTTP API → JSON → 写入 cattle_climate.db
输出表：pasture_weather_125 (point_id, region, lat, lon, date, temp_mean, precip_sum, humidity_mean, thi)

日配额：Open-Meteo 10,000次/日，125点×1次=125次/日，远低于限制。
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    date_offset,
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "pasture_weather_125"
TIMEOUT = 120

# 125 个牧场点位定义
PASTURE_125_POINTS: list[dict] = [
    # ── 巴西 Cerrado + Pantanal + 南部草原 (25点) ──
    {"point_id": "BR-01", "region": "brazil_cerrado", "lat": -15.0, "lon": -53.0, "label": "巴西塞拉多-1"},
    {"point_id": "BR-02", "region": "brazil_cerrado", "lat": -14.5, "lon": -52.0, "label": "巴西塞拉多-2"},
    {"point_id": "BR-03", "region": "brazil_cerrado", "lat": -16.0, "lon": -54.0, "label": "巴西塞拉多-3"},
    {"point_id": "BR-04", "region": "brazil_cerrado", "lat": -15.5, "lon": -51.5, "label": "巴西塞拉多-4"},
    {"point_id": "BR-05", "region": "brazil_cerrado", "lat": -14.0, "lon": -53.5, "label": "巴西塞拉多-5"},
    {"point_id": "BR-06", "region": "brazil_cerrado", "lat": -16.5, "lon": -52.5, "label": "巴西塞拉多-6"},
    {"point_id": "BR-07", "region": "brazil_cerrado", "lat": -15.2, "lon": -50.5, "label": "巴西塞拉多-7"},
    {"point_id": "BR-08", "region": "brazil_cerrado", "lat": -13.5, "lon": -54.0, "label": "巴西塞拉多-8"},
    {"point_id": "BR-09", "region": "brazil_pantanal", "lat": -18.0, "lon": -56.5, "label": "巴西潘塔纳尔-1"},
    {"point_id": "BR-10", "region": "brazil_pantanal", "lat": -17.5, "lon": -57.0, "label": "巴西潘塔纳尔-2"},
    {"point_id": "BR-11", "region": "brazil_pantanal", "lat": -18.5, "lon": -56.0, "label": "巴西潘塔纳尔-3"},
    {"point_id": "BR-12", "region": "brazil_pantanal", "lat": -19.0, "lon": -57.5, "label": "巴西潘塔纳尔-4"},
    {"point_id": "BR-13", "region": "brazil_south", "lat": -24.0, "lon": -52.0, "label": "巴西南部草原-1"},
    {"point_id": "BR-14", "region": "brazil_south", "lat": -25.0, "lon": -51.5, "label": "巴西南部草原-2"},
    {"point_id": "BR-15", "region": "brazil_south", "lat": -26.0, "lon": -53.0, "label": "巴西南部草原-3"},
    {"point_id": "BR-16", "region": "brazil_south", "lat": -23.5, "lon": -50.5, "label": "巴西南部草原-4"},
    {"point_id": "BR-17", "region": "brazil_south", "lat": -27.0, "lon": -52.5, "label": "巴西南部草原-5"},
    {"point_id": "BR-18", "region": "brazil_south", "lat": -22.0, "lon": -51.0, "label": "巴西南部草原-6"},
    {"point_id": "BR-19", "region": "brazil_south", "lat": -28.0, "lon": -53.5, "label": "巴西南部草原-7"},
    {"point_id": "BR-20", "region": "brazil_south", "lat": -21.5, "lon": -52.0, "label": "巴西南部草原-8"},
    {"point_id": "BR-21", "region": "brazil_south", "lat": -29.0, "lon": -54.0, "label": "巴西南部草原-9"},
    {"point_id": "BR-22", "region": "brazil_cerrado", "lat": -12.5, "lon": -50.0, "label": "巴西塞拉多-9"},
    {"point_id": "BR-23", "region": "brazil_cerrado", "lat": -17.0, "lon": -49.5, "label": "巴西塞拉多-10"},
    {"point_id": "BR-24", "region": "brazil_pantanal", "lat": -20.0, "lon": -55.0, "label": "巴西潘塔纳尔-5"},
    {"point_id": "BR-25", "region": "brazil_south", "lat": -30.0, "lon": -55.0, "label": "巴西南部草原-10"},
    # ── 阿根廷 Pampas + Chaco + Patagonia (20点) ──
    {"point_id": "AR-01", "region": "argentina_pampas", "lat": -34.0, "lon": -62.0, "label": "阿根廷潘帕斯-1"},
    {"point_id": "AR-02", "region": "argentina_pampas", "lat": -33.5, "lon": -61.0, "label": "阿根廷潘帕斯-2"},
    {"point_id": "AR-03", "region": "argentina_pampas", "lat": -35.0, "lon": -63.0, "label": "阿根廷潘帕斯-3"},
    {"point_id": "AR-04", "region": "argentina_pampas", "lat": -34.5, "lon": -60.5, "label": "阿根廷潘帕斯-4"},
    {"point_id": "AR-05", "region": "argentina_pampas", "lat": -36.0, "lon": -62.5, "label": "阿根廷潘帕斯-5"},
    {"point_id": "AR-06", "region": "argentina_pampas", "lat": -33.0, "lon": -59.5, "label": "阿根廷潘帕斯-6"},
    {"point_id": "AR-07", "region": "argentina_pampas", "lat": -37.0, "lon": -61.0, "label": "阿根廷潘帕斯-7"},
    {"point_id": "AR-08", "region": "argentina_pampas", "lat": -35.5, "lon": -59.0, "label": "阿根廷潘帕斯-8"},
    {"point_id": "AR-09", "region": "argentina_chaco", "lat": -27.0, "lon": -60.0, "label": "阿根廷查科-1"},
    {"point_id": "AR-10", "region": "argentina_chaco", "lat": -26.5, "lon": -59.0, "label": "阿根廷查科-2"},
    {"point_id": "AR-11", "region": "argentina_chaco", "lat": -28.0, "lon": -61.0, "label": "阿根廷查科-3"},
    {"point_id": "AR-12", "region": "argentina_patagonia", "lat": -40.0, "lon": -65.0, "label": "阿根廷巴塔哥尼亚-1"},
    {"point_id": "AR-13", "region": "argentina_patagonia", "lat": -42.0, "lon": -66.0, "label": "阿根廷巴塔哥尼亚-2"},
    {"point_id": "AR-14", "region": "argentina_pampas", "lat": -38.0, "lon": -60.0, "label": "阿根廷潘帕斯-9"},
    {"point_id": "AR-15", "region": "argentina_pampas", "lat": -32.5, "lon": -58.0, "label": "阿根廷潘帕斯-10"},
    {"point_id": "AR-16", "region": "argentina_chaco", "lat": -29.0, "lon": -62.0, "label": "阿根廷查科-4"},
    {"point_id": "AR-17", "region": "argentina_chaco", "lat": -25.0, "lon": -58.0, "label": "阿根廷查科-5"},
    {"point_id": "AR-18", "region": "argentina_patagonia", "lat": -44.0, "lon": -67.0, "label": "阿根廷巴塔哥尼亚-3"},
    {"point_id": "AR-19", "region": "argentina_pampas", "lat": -31.0, "lon": -60.0, "label": "阿根廷潘帕斯-11"},
    {"point_id": "AR-20", "region": "argentina_pampas", "lat": -39.0, "lon": -63.0, "label": "阿根廷潘帕斯-12"},
    # ── 澳大利亚 QLD + NSW + VIC + WA (25点) ──
    {"point_id": "AU-01", "region": "australia_qld", "lat": -22.0, "lon": 144.0, "label": "澳大利亚昆士兰-1"},
    {"point_id": "AU-02", "region": "australia_qld", "lat": -21.5, "lon": 145.0, "label": "澳大利亚昆士兰-2"},
    {"point_id": "AU-03", "region": "australia_qld", "lat": -23.0, "lon": 143.0, "label": "澳大利亚昆士兰-3"},
    {"point_id": "AU-04", "region": "australia_qld", "lat": -20.0, "lon": 146.0, "label": "澳大利亚昆士兰-4"},
    {"point_id": "AU-05", "region": "australia_qld", "lat": -24.0, "lon": 142.0, "label": "澳大利亚昆士兰-5"},
    {"point_id": "AU-06", "region": "australia_qld", "lat": -19.0, "lon": 147.0, "label": "澳大利亚昆士兰-6"},
    {"point_id": "AU-07", "region": "australia_nsw", "lat": -32.0, "lon": 147.0, "label": "澳大利亚新南威尔士-1"},
    {"point_id": "AU-08", "region": "australia_nsw", "lat": -31.5, "lon": 146.0, "label": "澳大利亚新南威尔士-2"},
    {"point_id": "AU-09", "region": "australia_nsw", "lat": -33.0, "lon": 148.0, "label": "澳大利亚新南威尔士-3"},
    {"point_id": "AU-10", "region": "australia_nsw", "lat": -30.0, "lon": 145.0, "label": "澳大利亚新南威尔士-4"},
    {"point_id": "AU-11", "region": "australia_nsw", "lat": -34.0, "lon": 149.0, "label": "澳大利亚新南威尔士-5"},
    {"point_id": "AU-12", "region": "australia_vic", "lat": -37.0, "lon": 144.0, "label": "澳大利亚维多利亚-1"},
    {"point_id": "AU-13", "region": "australia_vic", "lat": -36.5, "lon": 145.0, "label": "澳大利亚维多利亚-2"},
    {"point_id": "AU-14", "region": "australia_vic", "lat": -38.0, "lon": 143.0, "label": "澳大利亚维多利亚-3"},
    {"point_id": "AU-15", "region": "australia_vic", "lat": -35.0, "lon": 146.0, "label": "澳大利亚维多利亚-4"},
    {"point_id": "AU-16", "region": "australia_wa", "lat": -32.0, "lon": 117.0, "label": "澳大利亚西澳-1"},
    {"point_id": "AU-17", "region": "australia_wa", "lat": -31.0, "lon": 116.0, "label": "澳大利亚西澳-2"},
    {"point_id": "AU-18", "region": "australia_wa", "lat": -33.0, "lon": 118.0, "label": "澳大利亚西澳-3"},
    {"point_id": "AU-19", "region": "australia_wa", "lat": -30.0, "lon": 115.0, "label": "澳大利亚西澳-4"},
    {"point_id": "AU-20", "region": "australia_qld", "lat": -25.0, "lon": 141.0, "label": "澳大利亚昆士兰-7"},
    {"point_id": "AU-21", "region": "australia_nsw", "lat": -29.0, "lon": 150.0, "label": "澳大利亚新南威尔士-6"},
    {"point_id": "AU-22", "region": "australia_nsw", "lat": -35.0, "lon": 147.0, "label": "澳大利亚新南威尔士-7"},
    {"point_id": "AU-23", "region": "australia_vic", "lat": -39.0, "lon": 142.0, "label": "澳大利亚维多利亚-5"},
    {"point_id": "AU-24", "region": "australia_wa", "lat": -34.0, "lon": 119.0, "label": "澳大利亚西澳-5"},
    {"point_id": "AU-25", "region": "australia_qld", "lat": -18.0, "lon": 143.0, "label": "澳大利亚昆士兰-8"},
    # ── 美国 Central Plains + Corn Belt + Southeast (25点) ──
    {"point_id": "US-01", "region": "us_central", "lat": 37.0, "lon": -98.0, "label": "美国中部平原-1"},
    {"point_id": "US-02", "region": "us_central", "lat": 38.0, "lon": -97.0, "label": "美国中部平原-2"},
    {"point_id": "US-03", "region": "us_central", "lat": 36.0, "lon": -99.0, "label": "美国中部平原-3"},
    {"point_id": "US-04", "region": "us_central", "lat": 39.0, "lon": -96.0, "label": "美国中部平原-4"},
    {"point_id": "US-05", "region": "us_central", "lat": 35.0, "lon": -100.0, "label": "美国中部平原-5"},
    {"point_id": "US-06", "region": "us_central", "lat": 40.0, "lon": -95.0, "label": "美国中部平原-6"},
    {"point_id": "US-07", "region": "us_central", "lat": 34.0, "lon": -101.0, "label": "美国中部平原-7"},
    {"point_id": "US-08", "region": "us_corn_belt", "lat": 41.0, "lon": -90.0, "label": "美国玉米带-1"},
    {"point_id": "US-09", "region": "us_corn_belt", "lat": 42.0, "lon": -89.0, "label": "美国玉米带-2"},
    {"point_id": "US-10", "region": "us_corn_belt", "lat": 40.5, "lon": -91.0, "label": "美国玉米带-3"},
    {"point_id": "US-11", "region": "us_corn_belt", "lat": 41.5, "lon": -88.0, "label": "美国玉米带-4"},
    {"point_id": "US-12", "region": "us_corn_belt", "lat": 39.5, "lon": -92.0, "label": "美国玉米带-5"},
    {"point_id": "US-13", "region": "us_corn_belt", "lat": 43.0, "lon": -87.0, "label": "美国玉米带-6"},
    {"point_id": "US-14", "region": "us_corn_belt", "lat": 38.5, "lon": -93.0, "label": "美国玉米带-7"},
    {"point_id": "US-15", "region": "us_southeast", "lat": 33.0, "lon": -85.0, "label": "美国东南-1"},
    {"point_id": "US-16", "region": "us_southeast", "lat": 32.0, "lon": -84.0, "label": "美国东南-2"},
    {"point_id": "US-17", "region": "us_southeast", "lat": 34.0, "lon": -86.0, "label": "美国东南-3"},
    {"point_id": "US-18", "region": "us_southeast", "lat": 31.0, "lon": -83.0, "label": "美国东南-4"},
    {"point_id": "US-19", "region": "us_southeast", "lat": 35.0, "lon": -87.0, "label": "美国东南-5"},
    {"point_id": "US-20", "region": "us_central", "lat": 33.0, "lon": -102.0, "label": "美国中部平原-8"},
    {"point_id": "US-21", "region": "us_corn_belt", "lat": 44.0, "lon": -86.0, "label": "美国玉米带-8"},
    {"point_id": "US-22", "region": "us_central", "lat": 41.0, "lon": -99.0, "label": "美国中部平原-9"},
    {"point_id": "US-23", "region": "us_central", "lat": 32.0, "lon": -103.0, "label": "美国中部平原-10"},
    {"point_id": "US-24", "region": "us_corn_belt", "lat": 37.5, "lon": -94.0, "label": "美国玉米带-9"},
    {"point_id": "US-25", "region": "us_southeast", "lat": 30.0, "lon": -82.0, "label": "美国东南-6"},
    # ── 乌拉圭/巴拉圭 (10点) ──
    {"point_id": "UP-01", "region": "uruguay", "lat": -33.0, "lon": -56.0, "label": "乌拉圭-1"},
    {"point_id": "UP-02", "region": "uruguay", "lat": -32.0, "lon": -55.0, "label": "乌拉圭-2"},
    {"point_id": "UP-03", "region": "uruguay", "lat": -34.0, "lon": -57.0, "label": "乌拉圭-3"},
    {"point_id": "UP-04", "region": "uruguay", "lat": -31.0, "lon": -54.0, "label": "乌拉圭-4"},
    {"point_id": "UP-05", "region": "uruguay", "lat": -33.5, "lon": -55.5, "label": "乌拉圭-5"},
    {"point_id": "UP-06", "region": "paraguay", "lat": -23.0, "lon": -58.0, "label": "巴拉圭-1"},
    {"point_id": "UP-07", "region": "paraguay", "lat": -22.0, "lon": -57.0, "label": "巴拉圭-2"},
    {"point_id": "UP-08", "region": "paraguay", "lat": -24.0, "lon": -59.0, "label": "巴拉圭-3"},
    {"point_id": "UP-09", "region": "paraguay", "lat": -21.5, "lon": -56.5, "label": "巴拉圭-4"},
    {"point_id": "UP-10", "region": "paraguay", "lat": -25.0, "lon": -57.5, "label": "巴拉圭-5"},
    # ── 欧洲 法国 + 爱尔兰 + 德国 (10点) ──
    {"point_id": "EU-01", "region": "europe_france", "lat": 47.0, "lon": 2.0, "label": "欧洲法国-1"},
    {"point_id": "EU-02", "region": "europe_france", "lat": 46.0, "lon": 3.0, "label": "欧洲法国-2"},
    {"point_id": "EU-03", "region": "europe_france", "lat": 48.0, "lon": 1.0, "label": "欧洲法国-3"},
    {"point_id": "EU-04", "region": "europe_france", "lat": 45.0, "lon": 4.0, "label": "欧洲法国-4"},
    {"point_id": "EU-05", "region": "europe_ireland", "lat": 53.0, "lon": -7.0, "label": "欧洲爱尔兰-1"},
    {"point_id": "EU-06", "region": "europe_ireland", "lat": 52.5, "lon": -8.0, "label": "欧洲爱尔兰-2"},
    {"point_id": "EU-07", "region": "europe_ireland", "lat": 53.5, "lon": -6.0, "label": "欧洲爱尔兰-3"},
    {"point_id": "EU-08", "region": "europe_germany", "lat": 51.0, "lon": 9.0, "label": "欧洲德国-1"},
    {"point_id": "EU-09", "region": "europe_germany", "lat": 50.0, "lon": 10.0, "label": "欧洲德国-2"},
    {"point_id": "EU-10", "region": "europe_germany", "lat": 52.0, "lon": 8.0, "label": "欧洲德国-3"},
    # ── 新西兰 (10点) ──
    {"point_id": "NZ-01", "region": "new_zealand", "lat": -39.0, "lon": 175.0, "label": "新西兰北岛-1"},
    {"point_id": "NZ-02", "region": "new_zealand", "lat": -38.0, "lon": 176.0, "label": "新西兰北岛-2"},
    {"point_id": "NZ-03", "region": "new_zealand", "lat": -40.0, "lon": 174.0, "label": "新西兰北岛-3"},
    {"point_id": "NZ-04", "region": "new_zealand", "lat": -37.0, "lon": 177.0, "label": "新西兰北岛-4"},
    {"point_id": "NZ-05", "region": "new_zealand", "lat": -41.0, "lon": 173.0, "label": "新西兰北岛-5"},
    {"point_id": "NZ-06", "region": "new_zealand", "lat": -44.0, "lon": 170.0, "label": "新西兰南岛-1"},
    {"point_id": "NZ-07", "region": "new_zealand", "lat": -43.0, "lon": 171.0, "label": "新西兰南岛-2"},
    {"point_id": "NZ-08", "region": "new_zealand", "lat": -45.0, "lon": 169.0, "label": "新西兰南岛-3"},
    {"point_id": "NZ-09", "region": "new_zealand", "lat": -42.0, "lon": 172.0, "label": "新西兰南岛-4"},
    {"point_id": "NZ-10", "region": "new_zealand", "lat": -46.0, "lon": 168.0, "label": "新西兰南岛-5"},
]

API_URL = "https://archive-api.open-meteo.com/v1/era5"


async def fetch_pasture_weather_125(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Open-Meteo 下载 125 点牧场气象数据并写入源 DB。

    分批次调用（每批 25 点，间隔 2 秒），避免 API 限流。

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS pasture_weather_125 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            point_id TEXT NOT NULL,
            region TEXT NOT NULL,
            lat REAL,
            lon REAL,
            date TEXT NOT NULL,
            temp_mean REAL,
            temp_max REAL,
            temp_min REAL,
            precip_sum REAL,
            humidity_mean REAL,
            wind_speed REAL,
            thi REAL,
            source TEXT DEFAULT 'open_meteo_era5',
            UNIQUE(point_id, date)
        )
    """)
    conn.commit()

    total_inserted = 0
    total_errors = 0

    # 增量检查：6h 间隔跳过
    if not full_refresh:
        if should_skip_api_call(conn, SOURCE, min_interval_hours=6):
            logger.info("PastureWeather125: skipped — within 6h interval")
            try:
                row_count = conn.execute("SELECT COUNT(*) FROM pasture_weather_125").fetchone()[0]
                record_fetch_meta(conn, SOURCE, row_count=row_count)
            except Exception as _e:
                logger.warning(
                    "Swallowed exception (non-fatal, observability added): %s",
                    _e, exc_info=True,
                )
            conn.close()
            return {"inserted": 0, "skipped": 1, "errors": 0}

    # 分 5 批次，每批 25 点
    batch_size = 25
    batches = [PASTURE_125_POINTS[i : i + batch_size] for i in range(0, len(PASTURE_125_POINTS), batch_size)]

    # 时间范围：增量模式下从上次最后日期的前一天开始，否则最近 5 年
    end_date = datetime.utcnow()
    if not full_refresh:
        last_date = get_last_date(conn, "pasture_weather_125", "date")
        if last_date:
            start_date_str = date_offset(last_date, -1)
        else:
            start_date_str = (end_date - timedelta(days=5 * 365)).strftime("%Y-%m-%d")
    else:
        start_date_str = (end_date - timedelta(days=5 * 365)).strftime("%Y-%m-%d")

    async with guarded_session() as session:
        for batch_idx, batch in enumerate(batches):
            logger.info("PastureWeather125: batch %d/%d (%d points)", batch_idx + 1, len(batches), len(batch))

            for point in batch:
                try:
                    params = {
                        "latitude": point["lat"],
                        "longitude": point["lon"],
                        "start_date": start_date_str,
                        "end_date": end_date.strftime("%Y-%m-%d"),
                        "daily": [
                            "temperature_2m_mean",
                            "temperature_2m_max",
                            "temperature_2m_min",
                            "precipitation_sum",
                            "relative_humidity_2m_mean",
                            "wind_speed_10m_mean",
                        ],
                        "timezone": "auto",
                    }

                    async with session.get(
                        API_URL, params=params, timeout=aiohttp.ClientTimeout(total=TIMEOUT)
                    ) as resp:
                        if resp.status != 200:
                            logger.warning("PastureWeather125: %s returned %d", point["point_id"], resp.status)
                            total_errors += 1
                            continue

                        data = await resp.json()
                        daily = data.get("daily", {})

                        if not daily or "time" not in daily:
                            logger.warning("PastureWeather125: %s no daily data", point["point_id"])
                            total_errors += 1
                            continue

                        times = daily["time"]
                        temps = daily.get("temperature_2m_mean", [])
                        temps_max = daily.get("temperature_2m_max", [])
                        temps_min = daily.get("temperature_2m_min", [])
                        precips = daily.get("precipitation_sum", [])
                        humidities = daily.get("relative_humidity_2m_mean", [])
                        winds = daily.get("wind_speed_10m_mean", [])

                        point_inserted = 0
                        for i, date_str in enumerate(times):
                            temp = temps[i] if i < len(temps) else None
                            temp_max = temps_max[i] if i < len(temps_max) else None
                            temp_min = temps_min[i] if i < len(temps_min) else None
                            precip = precips[i] if i < len(precips) else None
                            humidity = humidities[i] if i < len(humidities) else None
                            wind = winds[i] if i < len(winds) else None

                            # 计算 THI (Temperature-Humidity Index)
                            thi = None
                            if temp is not None and humidity is not None:
                                thi = round(0.8 * temp + (humidity / 100) * (temp - 14.4) + 46.4, 2)

                            try:
                                conn.execute(
                                    """INSERT INTO pasture_weather_125
                                       (point_id, region, lat, lon, date,
                                        temp_mean, temp_max, temp_min,
                                        precip_sum, humidity_mean, wind_speed, thi)
                                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                       ON CONFLICT(point_id, date) DO UPDATE SET
                                        region=excluded.region,
                                        lat=excluded.lat,
                                        lon=excluded.lon,
                                        temp_mean=excluded.temp_mean,
                                        temp_max=excluded.temp_max,
                                        temp_min=excluded.temp_min,
                                        precip_sum=excluded.precip_sum,
                                        humidity_mean=excluded.humidity_mean,
                                        wind_speed=excluded.wind_speed,
                                        thi=excluded.thi""",
                                    (
                                        point["point_id"],
                                        point["region"],
                                        point["lat"],
                                        point["lon"],
                                        date_str,
                                        temp,
                                        temp_max,
                                        temp_min,
                                        precip,
                                        humidity,
                                        wind,
                                        thi,
                                    ),
                                )
                                point_inserted += 1
                            except Exception:
                                logger.exception("Unexpected error in pasture_weather_125_adapter")

                                continue

                        conn.commit()
                        total_inserted += point_inserted
                        logger.debug("PastureWeather125: %s — %d rows", point["point_id"], point_inserted)

                except asyncio.TimeoutError:
                    logger.warning("PastureWeather125: %s timeout", point["point_id"])
                    total_errors += 1
                except Exception as exc:
                    logger.exception("PastureWeather125: %s error: %s", point["point_id"], exc)
                    total_errors += 1

            # 批次间隔 2 秒
            if batch_idx < len(batches) - 1:
                await asyncio.sleep(2)

    # 记录获取元数据
    try:
        last_date = get_last_date(conn, "pasture_weather_125", "date")
        cur = conn.execute("SELECT COUNT(*) FROM pasture_weather_125")
        row_count = cur.fetchone()[0]
        record_fetch_meta(conn, SOURCE, last_date=last_date, row_count=row_count)
    except Exception as exc:
        logger.debug("PastureWeather125: record_fetch_meta error: %s", exc)

    conn.close()
    logger.info(
        "PastureWeather125: done — %d inserted, %d errors",
        total_inserted,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}
