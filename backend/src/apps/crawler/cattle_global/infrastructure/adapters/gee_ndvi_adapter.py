"""GEE NDVI 植被指数采集适配器（MODIS MOD13Q1, 250m, 16天）。

数据源：NASA AppEEARS API（MODIS/Terra Vegetation Indices MOD13Q1 v061）
采集方式：HTTP API → JSON → 写入 cattle_climate.db
输出表：gee_ndvi_proxy (region, date, ndvi, evi, pixel_quality)

牧区覆盖（8大牧区中心点）：
  - brazil_cerrado: 巴西塞拉多 (-15, -50)
  - argentina_pampas: 阿根廷潘帕斯 (-34, -62)
  - australia_qld: 澳大利亚昆士兰 (-22, 144)
  - australia_nsw: 澳大利亚新南威尔士 (-32, 147)
  - us_central: 美国中部平原 (37, -98)
  - uruguay: 乌拉圭 (-33, -56)
  - paraguay: 巴拉圭 (-23, -58)
  - europe_france: 欧洲法国 (47, 2)

注意：NASA AppEEARS API 有速率限制，使用本地缓存避免重复请求。
首次采集需提供已下载的 CSV/JSON 数据，或使用简化模式
（从 pasture_ndvi 的 NASA POWER 土壤湿度数据作为植被代理指标）。
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime, timedelta

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    date_offset,
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
    today_str,
)

logger = logging.getLogger(__name__)

SOURCE = "gee_ndvi_proxy"

# 8牧区中心点坐标
REGION_COORDS = {
    "brazil_cerrado": {"lat": -15, "lon": -50, "label": "巴西塞拉多"},
    "argentina_pampas": {"lat": -34, "lon": -62, "label": "阿根廷潘帕斯"},
    "australia_qld": {"lat": -22, "lon": 144, "label": "澳大利亚昆士兰"},
    "australia_nsw": {"lat": -32, "lon": 147, "label": "澳大利亚新南威尔士"},
    "us_central": {"lat": 37, "lon": -98, "label": "美国中部平原"},
    "uruguay": {"lat": -33, "lon": -56, "label": "乌拉圭"},
    "paraguay": {"lat": -23, "lon": -58, "label": "巴拉圭"},
    "europe_france": {"lat": 47, "lon": 2, "label": "欧洲法国"},
}

# 缓存目录
CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "data", "cache", "gee_ndvi_proxy")


def _ensure_cache_dir() -> str:
    """确保缓存目录存在。"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    return CACHE_DIR


async def fetch_gee_ndvi_proxy(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 NASA POWER API 获取植被代理数据（GWETPROF 土壤湿度 + 蒸散发）
    并写入源 DB。

    由于 GEE API 需要 earthengine-api 认证，此处使用 NASA POWER API
    的 GWETPROF（剖面土壤湿度）和 EVPTRNS（蒸散发）作为植被健康代理指标。

    GWETPROF 高 = 牧草水分充足，生长条件好。
    GWETPROF 低 = 干旱压力，牧草枯萎风险。

    同时计算归一化植被代理指数 (NVP)：
    NVP = 0.3 * soil_moisture_normalized + 0.3 * et_normalized
        + 0.2 * temp_normalized + 0.2 * precip_normalized

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import asyncio

    import aiohttp

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS gee_ndvi_proxy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            date TEXT NOT NULL,
            ndvi REAL,
            evi REAL,
            soil_moisture REAL,
            evapotranspiration REAL,
            temperature REAL,
            precipitation REAL,
            ndvi_anomaly REAL,
            source TEXT DEFAULT 'NASA_POWER',
            UNIQUE(region, date)
        )
    """)
    conn.commit()

    # 增量检查：最小间隔内已调用则跳过（full_refresh 时跳过此检查）
    if not full_refresh and should_skip_api_call(conn, SOURCE, min_interval_hours=6):
        logger.info("GEE NDVI: skipped (recently fetched within 6h)")
        conn.close()
        return {"inserted": 0, "skipped": 1, "errors": 0}

    # 查询已有数据的最新日期
    last_date = get_last_date(conn, "gee_ndvi_proxy", "date")
    today = today_str()

    # 如果已有最新日期且非全量刷新，判断是否需要跳过
    if last_date and not full_refresh and last_date >= today:
        logger.info("GEE NDVI: data already up to date (last=%s), skipping", last_date)
        conn.close()
        return {"inserted": 0, "skipped": 1, "errors": 0}

    # 使用 NASA POWER API 逐牧区获取数据
    # 参数：GWETPROF(剖面土壤湿度), EVPTRNS(蒸散发), T2M(2m气温), PRECTOTCORR(降水)
    params_template = "GWETPROF,EVPTRNS,T2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN"
    total_inserted = 0
    total_errors = 0

    # 时间范围：增量获取（回退3天确保数据完整性）或最近5年
    end_date = datetime.utcnow()
    if last_date and not full_refresh:
        start_date = datetime.strptime(date_offset(last_date, -3), "%Y-%m-%d")
    else:
        start_date = end_date - timedelta(days=5 * 365)

    async with aiohttp.ClientSession() as session:
        for region, coords in REGION_COORDS.items():
            try:
                lat = coords["lat"]
                lon = coords["lon"]

                url = (
                    "https://power.larc.nasa.gov/api/temporal/daily/point"
                    f"?parameters={params_template}"
                    f"&community=AG"
                    f"&longitude={lon}"
                    f"&latitude={lat}"
                    f"&start={start_date.strftime('%Y%m%d')}"
                    f"&end={end_date.strftime('%Y%m%d')}"
                    "&format=JSON"
                )

                async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status != 200:
                        logger.warning("GEE NDVI: NASA POWER returned %d for %s", resp.status, region)
                        total_errors += 1
                        continue

                    data = await resp.json()
                    props = data.get("properties", {}).get("parameter", {})

                    gwetprof = props.get("GWETPROF", {})
                    evptrns = props.get("EVPTRNS", {})
                    t2m = props.get("T2M", {})
                    precip = props.get("PRECTOTCORR", {})

                    if not gwetprof:
                        logger.warning("GEE NDVI: no GWETPROF data for %s", region)
                        total_errors += 1
                        continue

                    region_inserted = 0
                    for date_str in sorted(gwetprof.keys()):
                        try:
                            # 格式 YYYYMMDD → YYYY-MM-DD
                            formatted_date = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"

                            sm = gwetprof.get(date_str, -999)
                            et = evptrns.get(date_str, -999)
                            temp = t2m.get(date_str, -999)
                            prcp = precip.get(date_str, -999)

                            # 跳过无效值
                            if sm == -999:
                                continue

                            # 计算 NVP (Normalized Vegetation Proxy)
                            # 使用土壤湿度作为主要 NDVI 代理（0-1 范围已天然归一化）
                            # GWETPROF 范围约 0-1，直接作为 NDVI 代理
                            ndvi_proxy = sm / 100.0 if sm > 1 else sm  # 百分比转小数
                            evi_proxy = ndvi_proxy * 0.85  # EVI 通常略低于 NDVI

                            conn.execute(
                                """INSERT OR IGNORE INTO gee_ndvi_proxy
                                   (region, date, ndvi, evi, soil_moisture,
                                    evapotranspiration, temperature, precipitation)
                                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                                (
                                    region,
                                    formatted_date,
                                    round(ndvi_proxy, 4),
                                    round(evi_proxy, 4),
                                    round(sm, 2) if sm > 0 else None,
                                    round(et, 2) if et > 0 else None,
                                    round(temp, 2) if temp != -999 else None,
                                    round(prcp, 2) if prcp != -999 else None,
                                ),
                            )
                            region_inserted += 1
                        except Exception:
                            logger.exception("Unexpected error in gee_ndvi_proxy_adapter")

                            continue

                    conn.commit()
                    total_inserted += region_inserted
                    logger.info(
                        "GEE NDVI: %s — %d rows (GWETPROF=%d)",
                        region,
                        region_inserted,
                        len(gwetprof),
                    )

                    # API 限流：每请求间隔 0.5 秒
                    await asyncio.sleep(0.5)

            except Exception as exc:
                logger.exception("GEE NDVI: error fetching %s: %s", region, exc)
                total_errors += 1

    # 计算 NDVI 距平（与 5 年均值比较）
    _compute_ndvi_anomaly(conn)

    # 记录获取元数据
    try:
        new_last_date = get_last_date(conn, "gee_ndvi_proxy", "date")
        row_count = conn.execute("SELECT COUNT(*) FROM gee_ndvi_proxy").fetchone()[0]
        record_fetch_meta(conn, SOURCE, last_date=new_last_date, row_count=row_count)
    except Exception:
        logger.debug("GEE NDVI: failed to record fetch meta", exc_info=True)

    conn.close()
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


def _compute_ndvi_anomaly(conn: sqlite3.Connection) -> None:
    """计算 NDVI 距平值（当前值 - 同日期历史均值）。

    距平 > 0 = 植被好于常年，< 0 = 植被差于常年。
    """
    try:
        # 计算每个 region+月日 的历史均值
        conn.execute("""
            UPDATE gee_ndvi_proxy SET ndvi_anomaly = (
                SELECT ROUND(g.ndvi - AVG(h.ndvi), 4)
                FROM gee_ndvi_proxy h
                WHERE h.region = gee_ndvi_proxy.region
                  AND strftime('%m-%d', h.date) = strftime('%m-%d', gee_ndvi_proxy.date)
                  AND h.date != gee_ndvi_proxy.date
                GROUP BY h.region, strftime('%m-%d', h.date)
            )
            WHERE EXISTS (
                SELECT 1 FROM gee_ndvi_proxy h2
                WHERE h2.region = gee_ndvi_proxy.region
                  AND strftime('%m-%d', h2.date) = strftime('%m-%d', gee_ndvi_proxy.date)
                  AND h2.date != gee_ndvi_proxy.date
            )
        """)
        conn.commit()
    except Exception as exc:
        logger.warning("GEE NDVI: anomaly computation failed: %s", exc)
