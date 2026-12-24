"""SPEI 干旱指数采集适配器。

方案：从 pasture_weather_monthly 表读取8牧区月降水+气温，
用Thornthwaite方法计算PET，再计算SPEI-01（1个月尺度）。

不依赖外部NetCDF下载，避免之前426MB文件HDF5损坏问题。

计算步骤：
  1. PET = Thornthwaite(月均温, 纬度)
  2. D = P - PET（水分平衡）
  3. SPEI = 标准化D序列（log-logistic分布）

输出表：cattle_climate.db / pasture_spei
  region, year, month, spei

依赖：pasture_weather_monthly 表有数据（需先执行PastureWeather采集）
"""

from __future__ import annotations

import logging
import math
import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_year,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "pasture_spei"

# 8牧区纬度（Thornthwaite PET计算需要）
REGION_LAT = {
    "brazil_cerrado": -15,
    "argentina_pampas": -34,
    "australia_qld": -22,
    "australia_nsw": -32,
    "us_central": 37,
    "uruguay": -33,
    "paraguay": -23,
    "europe_france": 47,
}


async def fetch_pasture_spei(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 pasture_weather_monthly 计算 SPEI-01 并写入源 DB。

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
        CREATE TABLE IF NOT EXISTS pasture_spei (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            spei REAL,
            pet REAL,
            water_balance REAL,
            UNIQUE(region, year, month)
        )
    """)
    conn.commit()

    # 检查 pasture_weather_monthly 是否有数据
    cur = conn.execute("SELECT COUNT(*) FROM pasture_weather_monthly")
    row = cur.fetchone()
    weather_count = int(row[0]) if row and row[0] is not None else 0
    if weather_count == 0:
        logger.warning("SPEI: pasture_weather_monthly is empty, run PastureWeather first")
        conn.close()
        return {"inserted": 0, "skipped": 1, "errors": 0}

    # 增量检查：SPEI 是月频计算，24h 间隔跳过
    if not full_refresh:
        if should_skip_api_call(conn, SOURCE, min_interval_hours=24):
            logger.info("SPEI: skipped — within 24h interval")
            try:
                row = conn.execute("SELECT COUNT(*) FROM pasture_spei").fetchone()
                row_count = int(row[0]) if row and row[0] is not None else 0
                record_fetch_meta(conn, SOURCE, row_count=row_count)
            except Exception as _e:
                logger.warning(
                    "Swallowed exception (non-fatal, observability added): %s",
                    _e, exc_info=True,
                )
            conn.close()
            return {"inserted": 0, "skipped": 1, "errors": 0}
        # 检查 SPEI 是否已是最新（与 pasture_weather_monthly 最新月份对比）
        try:
            last_spei_year = get_last_year(conn, "pasture_spei", "year")
            if last_spei_year:
                cur = conn.execute(
                    "SELECT MAX(printf('%04d-%02d', year, month)) FROM pasture_spei"
                )
                row = cur.fetchone()
                last_spei_ym = row[0] if row else None
                cur = conn.execute(
                    "SELECT MAX(printf('%04d-%02d', year, month)) FROM pasture_weather_monthly"
                )
                row = cur.fetchone()
                last_weather_ym = row[0] if row else None
                if last_spei_ym and last_weather_ym and last_spei_ym >= last_weather_ym:
                    logger.info("SPEI: already up to date (%s), skipping", last_spei_ym)
                    record_fetch_meta(conn, SOURCE, last_date=f"{last_spei_ym}-01")
                    conn.close()
                    return {"inserted": 0, "skipped": 1, "errors": 0}
        except Exception as exc:
            logger.debug("SPEI: incremental check error: %s", exc)

    for region, lat in REGION_LAT.items():
        try:
            # 读取该区域的月度数据
            rows = conn.execute(
                """
                SELECT year, month, temp_mean, precip_sum
                FROM pasture_weather_monthly
                WHERE region = ?
                ORDER BY year, month
                """,
                (region,),
            ).fetchall()

            if len(rows) < 12:
                logger.info("SPEI %s: only %d rows, need >=12, skipping", region, len(rows))
                total_skipped += 1
                continue

            # 构建时间序列
            years = [r[0] for r in rows]
            months = [r[1] for r in rows]
            temps = [r[2] for r in rows]
            precips = [r[3] for r in rows]

            # 计算PET (Thornthwaite)
            pets = _thornthwaite_pet(temps, months, abs(lat))

            # 计算水分平衡 D = P - PET
            d_values = []
            for i in range(len(rows)):
                p = precips[i] if precips[i] is not None else 0
                pet = pets[i]
                d_values.append(p - pet)

            # 计算SPEI-01（1个月尺度）
            spei_values = _calculate_spei(d_values)

            # 写入DB
            count = 0
            for i in range(len(rows)):
                spei = spei_values[i]
                pet = pets[i]
                d = d_values[i]
                if spei is None or math.isnan(spei):
                    continue
                conn.execute(
                    """
                    INSERT INTO pasture_spei (region, year, month, spei, pet, water_balance)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(region, year, month) DO UPDATE SET
                        spei=excluded.spei,
                        pet=excluded.pet,
                        water_balance=excluded.water_balance
                    """,
                    (region, years[i], months[i], round(spei, 4), round(pet, 2), round(d, 2)),
                )
                count += 1

            conn.commit()
            total_inserted += count
            logger.info("SPEI %s: %d rows computed", region, count)

        except Exception as exc:
            logger.error("SPEI %s: %s", region, exc)
            total_errors += 1

    # 记录获取元数据
    try:
        last_spei_year = get_last_year(conn, "pasture_spei", "year")
        if last_spei_year:
            cur = conn.execute(
                "SELECT MAX(printf('%04d-%02d', year, month)) FROM pasture_spei"
            )
            row = cur.fetchone()
            last_ym = row[0] if row else None
            last_date = f"{last_ym}-01" if last_ym else None
        else:
            last_date = None
        cur = conn.execute("SELECT COUNT(*) FROM pasture_spei")
        row = cur.fetchone()
        row_count = int(row[0]) if row and row[0] is not None else 0
        record_fetch_meta(conn, SOURCE, last_date=last_date, row_count=row_count)
    except Exception as exc:
        logger.debug("SPEI: record_fetch_meta error: %s", exc)

    conn.close()

    logger.info(
        "SPEI fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _thornthwaite_pet(temps: list[float | None], months: list[int], lat_abs: float) -> list[float]:
    """Thornthwaite 方法计算潜在蒸散量(PET)。

    PET = 16 * (N/12) * (10*T/I)^a  (mm/month)

    其中：
    - T = 月均温(℃)，负值视为0
    - N = 日照时长(小时)，由纬度和月份计算
    - I = 年热量指数 = Σ(T/5)^1.514 (全年12个月求和)
    - a = 6.75e-7*I^3 - 7.71e-5*I^2 + 0.01792*I + 0.49239
    """
    n = len(temps)

    # 计算年热量指数 I（用可用数据近似）
    i_values = []
    for t in temps:
        if t is not None and t > 0:
            i_values.append((t / 5.0) ** 1.514)
        else:
            i_values.append(0.0)
    I = sum(i_values)
    if I <= 0:
        return [0.0] * n

    a = 6.75e-7 * I**3 - 7.71e-5 * I**2 + 0.01792 * I + 0.49239

    pets = []
    for i in range(n):
        t = temps[i] if temps[i] is not None else 0
        t = max(t, 0)  # 负温视为0

        # 日照时长（简化计算，不考虑闰年）
        ndays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][months[i] - 1]
        # 太阳赤纬和日照时角
        delta = 23.45 * math.sin(
            math.radians(360 * (284 + sum([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][: months[i] - 1])) / 365)
        )
        phi = math.radians(lat_abs)
        # 日照时数 N
        try:
            cos_omega = -math.tan(phi) * math.tan(math.radians(delta))
            if cos_omega >= 1:
                N = 0  # 极夜
            elif cos_omega <= -1:
                N = 24  # 极昼
            else:
                omega = math.acos(cos_omega)
                N = 2 * math.degrees(omega) / 15
        except Exception:
            logger.exception("Unexpected error in pasture_spei_adapter")

            N = 12  # 默认值

        if t > 0 and I > 0:
            pet = 16 * (N / 12.0) * (10 * t / I) ** a * (ndays / 30.0)
        else:
            pet = 0.0

        pets.append(max(pet, 0.0))

    return pets


def _calculate_spei(d_values: list[float]) -> list[float | None]:
    """计算SPEI-01（1个月尺度的标准化降水蒸散指数）。

    SPEI = (D - mean) / std

    使用全部D值计算均值和标准差进行标准化。
    完整的SPEI应使用log-logistic分布，这里用正态近似简化。
    """
    n = len(d_values)
    if n < 3:
        return [None] * n

    # 过滤None
    valid = [(i, d) for i, d in enumerate(d_values) if d is not None]
    if len(valid) < 3:
        return [None] * n

    values = [d for _, d in valid]
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    std = math.sqrt(variance) if variance > 0 else 0

    if std == 0:
        return [0.0 if d is not None else None for d in d_values]

    result: list[float | None] = [None] * n
    for i, d in valid:
        result[i] = (d - mean) / std

    return result
