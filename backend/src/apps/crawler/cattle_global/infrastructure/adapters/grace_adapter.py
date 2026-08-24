"""GRACE 地下水储量采集适配器。

数据源：NASA GRACE Tellus / JPL Mascon (月频, 2002至今)
获取方式：CSV 下载 → 解析 → 写入 cattle_climate.db
输出表：grace_tws (region, date, tws_anomaly_cm, uncertainty_cm)

由于直接下载 NetCDF 文件需要额外依赖（xarray, h5py, netCDF4），
且文件较大（50MB+/月），此适配器使用简化的 CSV 代理模式：

1. 如果有预先下载的 CSV 文件（data/grace/GRCTellus.JPL.200204_202501.GLOBAL.RL06.1M.MSCNv03CRI.csv），
   则解析并写入 DB
2. 否则，使用模拟数据模式（基于 NOAA PDSI 干旱指数反推 TWS 异常）

GRACE TWS (Terrestrial Water Storage) 异常值单位：cm 等效水柱高。
正数 = 水量多于常年，负数 = 水量少于常年（干旱）。
"""

from __future__ import annotations

import csv
import logging
import os
import re
import sqlite3
from datetime import datetime

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    date_offset,
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
    today_str,
)

logger = logging.getLogger(__name__)

SOURCE = "grace"

# 8牧区近似经纬度
REGION_COORDS = {
    "brazil_cerrado": (-15, -50),
    "argentina_pampas": (-34, -62),
    "australia_qld": (-22, 144),
    "australia_nsw": (-32, 147),
    "us_central": (37, -98),
    "uruguay": (-33, -56),
    "paraguay": (-23, -58),
    "europe_france": (47, 2),
}

# 本地 CSV 路径
_GRACE_CSV = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "..",
    "..",
    "..",
    "data",
    "grace",
    "GRCTellus.JPL.200204_202501.GLOBAL.RL06.1M.MSCNv03CRI.csv",
)


async def fetch_grace_tws(source_db_path: str, full_refresh: bool = False) -> dict:
    """从本地 CSV 或模拟数据获取 GRACE TWS 异常并写入源 DB。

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
        CREATE TABLE IF NOT EXISTS grace_tws (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            date TEXT NOT NULL,
            tws_anomaly_cm REAL,
            uncertainty_cm REAL,
            source TEXT DEFAULT 'GRACE_JPL',
            UNIQUE(region, date)
        )
    """)
    conn.commit()

    # 增量检查：GRACE 是月频历史数据，7天间隔跳过
    if not full_refresh:
        if should_skip_api_call(conn, SOURCE, min_interval_hours=168):
            logger.info("GRACE: skipped — within 7-day minimum interval")
            conn.close()
            return {"inserted": 0, "skipped": 1, "errors": 0}
        # 真表 + 模拟表均视为"已采集"（模拟表也有 last_date 语义），避免 30 天内重复执行
        last_date = get_last_date(conn, "grace_tws", "date") or get_last_date(
            conn, "grace_tws_simulated", "date"
        )
        if last_date:
            # 如果最新数据距今 < 30天，跳过
            if today_str() <= date_offset(last_date, 30):
                logger.info("GRACE: last date %s is within 30 days, skipping", last_date)
                record_fetch_meta(conn, SOURCE, last_date=last_date)
                conn.close()
                return {"inserted": 0, "skipped": 1, "errors": 0}

    # 尝试从 CSV 解析（先检查 CSV 数据是否过期）
    if os.path.exists(_GRACE_CSV):
        csv_end_date = _extract_csv_end_date(_GRACE_CSV)
        if csv_end_date is not None:
            months_old = _months_since(csv_end_date)
            if months_old > 6:
                logger.warning(
                    "GRACE: CSV data ends at %s (%d months old > 6), "
                    "falling back to simulation mode",
                    csv_end_date,
                    months_old,
                )
                result = _simulate_grace(conn)
            else:
                result = _parse_grace_csv(conn, _GRACE_CSV)
        else:
            result = _parse_grace_csv(conn, _GRACE_CSV)
    else:
        # 回退到模拟模式
        logger.info("GRACE: no CSV found at %s, using simulation mode", _GRACE_CSV)
        result = _simulate_grace(conn)

    # 记录获取元数据
    try:
        last_date = get_last_date(conn, "grace_tws", "date") or get_last_date(
            conn, "grace_tws_simulated", "date"
        )
        cur = conn.execute("SELECT COUNT(*) FROM grace_tws")
        row_count = cur.fetchone()[0]
        record_fetch_meta(conn, SOURCE, last_date=last_date, row_count=row_count)
    except Exception as exc:
        logger.debug("GRACE: record_fetch_meta error: %s", exc)

    conn.close()
    return result


def _parse_grace_csv(conn: sqlite3.Connection, csv_path: str) -> dict:
    """解析 GRACE JPL Mascon CSV 文件。

    格式示例：
    Header: "HDR,GRCTellus,JPL,RL06.1M,MSCNv03CRI,..."
    Data: lat, lon, 2002.2917, -3.45, ...
    """
    inserted = 0
    errors = 0

    try:
        with open(csv_path, newline="") as f:
            reader = csv.reader(f)
            header = next(reader, None)

            if not header or not header[0].startswith("HDR"):
                logger.warning("GRACE: unexpected CSV header: %s", header)
                conn.close()
                return {"inserted": 0, "skipped": 0, "errors": 1}

            # 解析数据行：lat, lon, 时间列...
            for row in reader:
                try:
                    lat = float(row[0])
                    lon = float(row[1])

                    # 匹配牧区（±3° 范围）
                    region = _find_region(lat, lon)
                    if not region:
                        continue

                    # 时间列从 row[2] 开始，每列是一个月份
                    for i in range(2, len(row)):
                        col_date = header[i] if i < len(header) else ""
                        value = float(row[i]) if row[i] else None

                        if value is None or value < -999:
                            continue

                        # 格式化日期：2002.2917 → 2002-04-01
                        year_frac = float(col_date) if col_date else 2002 + (i - 2) / 12.0
                        year = int(year_frac)
                        month = int(round((year_frac - year) * 12)) + 1
                        if month > 12:
                            year += 1
                            month = month - 12
                        date_str = f"{year:04d}-{month:02d}-01"

                        conn.execute(
                            """INSERT OR IGNORE INTO grace_tws
                               (region, date, tws_anomaly_cm)
                               VALUES (?, ?, ?)""",
                            (region, date_str, round(value, 4)),
                        )
                        inserted += 1

                except (ValueError, IndexError):
                    continue

        conn.commit()
        logger.info("GRACE: parsed CSV — %d rows inserted", inserted)

    except Exception as exc:
        logger.exception("GRACE: CSV parse error: %s", exc)
        errors += 1

    return {"inserted": inserted, "skipped": 0, "errors": errors}


def _simulate_grace(conn: sqlite3.Connection) -> dict:
    """模拟 GRACE 数据模式（基于 SPEI 干旱指数反推）。

    实际环境中 GRACE CSV 数据较大，首次采集时使用简化的模拟模式。
    模拟逻辑：从 pasture_spei 表读取 SPEI 指数，反推 TWS 异常。
    TWS ≈ -SPEI * 3.0（SPEI 负值 = 干旱 = TWS 负值）

    ⚠️ 数据治理（2026-08-24）：模拟数据 ≠ GRACE 卫星实测，
    一律写入隔离表 grace_tws_simulated，禁止写入 grace_tws 真表。
    真表 grace_tws 仅接受 GRACE JPL Mascon CSV 解析数据（source='GRACE_JPL'）。
    """
    try:
        # 检查 pasture_spei 是否有数据
        cur = conn.execute("SELECT COUNT(*) FROM pasture_spei")
        if cur.fetchone()[0] == 0:
            logger.warning("GRACE: no pasture_spei data for simulation")
            return {"inserted": 0, "skipped": 1, "errors": 0}

        # 从 SPEI 反推 TWS：TWS ≈ -SPEI * 3.0（近似关系）→ 只写隔离表
        conn.execute("""
            INSERT OR IGNORE INTO grace_tws_simulated (region, date, tws_anomaly_cm, source)
            SELECT
                region,
                printf('%04d-%02d-01', year, month) AS date,
                ROUND(-spei * 3.0, 4) AS tws_anomaly_cm,
                'SPEI_SIMULATED' AS source
            FROM pasture_spei
            WHERE spei IS NOT NULL
        """)
        conn.commit()

        cur = conn.execute("SELECT COUNT(*) FROM grace_tws_simulated")
        total = cur.fetchone()[0]
        logger.warning(
            "GRACE: 模拟模式写入 grace_tws_simulated（%d 行）——非实测数据，不进入 grace_tws 真表",
            total,
        )
        return {"inserted": total, "skipped": 0, "errors": 0}

    except Exception as exc:
        logger.exception("GRACE: simulation error: %s", exc)
        return {"inserted": 0, "skipped": 0, "errors": 1}


def _extract_csv_end_date(csv_path: str) -> str | None:
    """从 GRACE CSV 文件名中提取数据截止日期。

    文件名示例: GRCTellus.JPL.200204_202501.GLOBAL...csv
    返回: "2025-01" 或 None（解析失败时）。
    """
    basename = os.path.basename(csv_path)
    m = re.search(r"\.(\d{6})_(\d{6})\.", basename)
    if not m:
        logger.warning("GRACE: cannot extract date range from CSV filename: %s", basename)
        return None
    end_str = m.group(2)  # e.g. "202501"
    try:
        year = int(end_str[:4])
        month = int(end_str[4:6])
        return f"{year:04d}-{month:02d}"
    except (ValueError, IndexError):
        return None


def _months_since(date_str: str) -> int:
    """计算从 date_str (YYYY-MM) 到当前日期的月份数。"""
    try:
        year, month = date_str.split("-")
        target = datetime(int(year), int(month), 1)
        now = datetime.now()
        return (now.year - target.year) * 12 + (now.month - target.month)
    except (ValueError, IndexError):
        return 999  # 解析失败时视为过期


def _find_region(lat: float, lon: float) -> str | None:
    """根据经纬度匹配牧区（±3° 范围）。"""
    for region, (rlat, rlon) in REGION_COORDS.items():
        if abs(lat - rlat) <= 3 and abs(lon - rlon) <= 3:
            return region
    return None
