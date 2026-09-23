"""GRACE 地下水储量采集适配器。

数据源：NASA GRACE Tellus / GSFC Mascon (月频, 2002至今)
获取方式：CSV 下载 → 解析 → 写入 cattle_climate.db
输出表：grace_tws (region, date, tws_anomaly_cm, uncertainty_cm)

由于直接下载 NetCDF 文件需要额外依赖（xarray, h5py, netCDF4），
且文件较大（530MB+），此适配器使用简化的网格 CSV 代理模式：

1. 如果本地有预先转换的网格 CSV（data/grace/GSFC.glb.200204_202603_RL06v2.0_OBP-ICE6GD.csv，
   由 _convert_mascon_nc_to_grid_csv.py 从官方 netCDF 抽取 8 牧区 ±3° 网格点生成），则解析并写入 DB
2. 模拟数据模式（_simulate_grace）自 2026-08-24 数据治理起**已禁用**，禁止任何加工/合成数据落库；
   2026-08-27 政策收紧：_simulate_grace 代码已整体删除，只保留真实 GSFC 解析路径

GRACE TWS (Terrestrial Water Storage) 异常值单位：cm 等效水柱高。
正数 = 水量多于常年，负数 = 水量少于常年（干旱）。

uncertainty_cm 接入评估（2026-08-25）：
  - GSFC 官方 uncertainty 是独立 mascon 级文件（Uncertainty_noise_2sigma_*.txt 73MB、
    Uncertainty_leakage_2sigma_*.txt 288KB，均为 mascon 编号→数值，非 0.5° 网格），
    netCDF 内无 uncertainty 变量，无法"直接转换"到网格 CSV。
  - 需 mascon 定位文件（Mascon_placement_file_gen6.txt）做空间映射，且当前 uncertainty_cm
    无任何下游消费（前端/API 未使用），故**评估为高成本/低收益，暂不接入**；表结构保留
    uncertainty_cm 列（默认 NULL）以备后续需要时补齐。
"""

from __future__ import annotations

import csv
import logging
import os
import re
import sqlite3
import time
from datetime import datetime

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    date_offset,
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
    today_str,
)

logger = logging.getLogger(__name__)

SOURCE = "grace"

# 数据来源标识（grace_tws.source 列）。
# 2026-08-25 数据接入结论：JPL mascon（PO.DAAC）需 Earthdata 凭证，当前环境不可匿名
# 程序化获取；经调研与用户/总监确认，采用 NASA GSFC mascon（官方可匿名下载，物理量与
# JPL 一致：GRACE/GRACE-FO 地表水储量异常 cm 等效水高）。为保持数据可追溯，source 列
# 如实标注 GRACE_GSFC（不冒充 GRACE_JPL）；后续若取得 Earthdata 凭证可切回 JPL 数据，
# 仅需把此常量改回 GRACE_JPL 并替换 data/grace/ 下的 CSV。
GRACE_SOURCE = "GRACE_GSFC"

# GRACE mascon CSV 下载源（PO.DAAC GRCTELLUS_MASCON_RL06_CRI_V3 / GSFC HALFDEGREE）。
# 真实下载端点由环境变量 GRACE_CSV_URL 提供（避免硬编码易失效 URL）；
# 未配置时不自动下载，退回本地已放置的 CSV（data/grace/），符合
# "真实数据需人工接入"的 2026-08-24 数据治理要求。
GRACE_DOWNLOAD_URL: str | None = None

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

# 本地 CSV 路径（GSFC.glb.200204_202603_RL06v2.0_OBP-ICE6GD.csv，
# 由 data/grace/_convert_mascon_nc_to_grid_csv.py 从官方 HALFDEGREE netCDF 转换而来）
# 2026-08-25 修复路径深度：本文件位于 backend/src/apps/crawler/cattle_global/
# infrastructure/adapters/，需上溯 7 级到项目根再进 data/grace（原 5 级只到
# backend/src/data/grace，实际数据在项目根 data/grace，导致找不到文件）。
_PROJECT_ROOT = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        "..",
        "..",
        "..",
        "..",
        "..",
    )
)
_GRACE_CSV = os.path.join(
    _PROJECT_ROOT,
    "data",
    "grace",
    "GSFC.glb.200204_202603_RL06v2.0_OBP-ICE6GD.csv",
)


async def fetch_grace_tws(source_db_path: str, full_refresh: bool = False, proxy_url: str | None = None) -> dict:
    """从本地 CSV 或模拟数据获取 GRACE TWS 异常并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）
        full_refresh: 强制全量刷新（跳过 7 天/30 天增量检查）
        proxy_url: 可选 HTTP 代理（透传 _download_grace_csv）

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
            source TEXT DEFAULT 'GRACE_GSFC',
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
        # 真表均视为"已采集"（有 last_date 语义），避免 30 天内重复执行
        last_date = get_last_date(conn, "grace_tws", "date")
        if last_date:
            # 如果最新数据距今 < 30天，跳过
            if today_str() <= date_offset(last_date, 30):
                logger.info("GRACE: last date %s is within 30 days, skipping", last_date)
                record_fetch_meta(conn, SOURCE, last_date=last_date)
                conn.close()
                return {"inserted": 0, "skipped": 1, "errors": 0}

    # 尝试获取 GRACE CSV：优先下载最新（若配置了 GRACE_CSV_URL 且可达），
    # 否则回退本地已放置的 CSV（data/grace/）；均无则保持 grace_tws 空表
    # （符合 2026-08-24 数据治理：禁止合成/模拟数据落库）。
    csv_path: str | None = None
    try:
        csv_path = await _download_grace_csv(proxy_url=proxy_url)
    except Exception as exc:  # noqa: BLE001
        logger.debug("GRACE: auto-download skipped: %s", exc)
    if not csv_path or not os.path.exists(csv_path):
        if os.path.exists(_GRACE_CSV):
            csv_path = _GRACE_CSV

    if csv_path and os.path.exists(csv_path):
        csv_end_date = _extract_csv_end_date(csv_path)
        if csv_end_date is not None:
            months_old = _months_since(csv_end_date)
            if months_old > 6:
                # 数据治理（2026-08-24）：模拟已禁用，不再回退合成数据。
                # 过期 CSV 仍解析入库（比空表更有价值），仅告警提示数据陈旧。
                logger.warning(
                    "GRACE: CSV ends at %s (%d months old > 6); 模拟已禁用，"
                    "仍解析现有 CSV（不回退合成数据，仅提示数据陈旧）",
                    csv_end_date,
                    months_old,
                )
        result = _parse_grace_csv(conn, csv_path)
    else:
        logger.info(
            "GRACE: no CSV available (download not configured/unreachable and none placed "
            "at %s); grace_tws remains empty per data governance",
            _GRACE_CSV,
        )
        result = {"inserted": 0, "skipped": 1, "errors": 0}

    # 记录获取元数据
    try:
        last_date = get_last_date(conn, "grace_tws", "date")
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
                        # 十进制年 → 月：用 floor 而非 round。GRACE 时间戳是"月中"十进制年
                        # （如 2002.2932=4月中、2002.3562=5月中），相邻月差 ~0.08，round 会把
                        # 两者折叠到同一个月（实测 255 月 → 204 月，月度数据丢失）。floor 则唯一
                        # 且正确（2026-08-25 修复，JPL/GSFC 实测文件均受影响）。
                        month = int((year_frac - year) * 12) + 1
                        if month > 12:
                            year += 1
                            month = month - 12
                        date_str = f"{year:04d}-{month:02d}-01"

                        conn.execute(
                            """INSERT OR IGNORE INTO grace_tws
                               (region, date, tws_anomaly_cm, source)
                               VALUES (?, ?, ?, ?)""",
                            (region, date_str, round(value, 4), GRACE_SOURCE),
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


def _extract_csv_end_date(csv_path: str) -> str | None:
    """从 GRACE CSV 文件名中提取数据截止日期。

    文件名示例: GRCTellus.JPL.200204_202501.GLOBAL...csv / GSFC.glb.200204_202603_RL06v2.0_...csv
    返回: "2025-01" 或 None（解析失败时）。
    """
    basename = os.path.basename(csv_path)
    # 兼容 JPL（.200204_202501.）与 GSFC（.200204_202603_）两种命名分隔符
    m = re.search(r"[._](\d{6})[_.](\d{6})[._]", basename)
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


def _file_older_than(path: str, days: int) -> bool:
    """返回 True 若文件修改时间早于 days 天前（或文件不存在）。"""
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return True
    return (time.time() - mtime) > days * 86400


async def _download_grace_csv(proxy_url: str | None = None, force: bool = False) -> str | None:
    """尝试从 GRACE 端点下载最新 CSV 到 data/grace/（自动刷新用）。

    返回本地路径；下载失败（网络不可达 / 未配置 URL）时回退到本地已放置的 CSV
    （若存在），符合 2026-08-24 数据治理：真实数据需人工接入、禁止合成兜底。

    下载策略（2026-08-30 修复此前短路 bug）：
    - 未配置 GRACE_CSV_URL：直接复用本地 CSV（无则不下载）。
    - 已配置 URL：仅当本地缺失 / 超过 90 天新鲜度窗口 / force=True 时下载；
      否则复用本地（避免每次运行重下 530MB+ 文件）。
    - 下载失败时回退本地 CSV（若存在），保证优雅降级。

    真实下载端点由环境变量 GRACE_CSV_URL 提供，避免硬编码易失效 URL
    （PO.DAAC / GSFC 直链常变更）。沙箱/内网不可达时静默回退本地。
    """
    target_dir = os.path.abspath(os.path.dirname(_GRACE_CSV))
    os.makedirs(target_dir, exist_ok=True)
    # 统一落盘文件名与 _GRACE_CSV 完全一致，否则下载成功也会因文件名不匹配找不到文件
    # （2026-08-25 修复：曾写 GRCTellus.JPL.GLOBAL... 无时间范围，与 _GRACE_CSV 不一致）。
    dest = os.path.abspath(_GRACE_CSV)
    url = os.environ.get("GRACE_CSV_URL") or GRACE_DOWNLOAD_URL

    # 未配置下载端点：直接回退本地已放置的 CSV（数据治理要求真实数据人工接入）
    if not url:
        if os.path.exists(dest):
            logger.debug("GRACE: GRACE_CSV_URL not configured, using local CSV %s", dest)
            return dest
        logger.debug("GRACE: GRACE_CSV_URL not configured, no local CSV at %s", dest)
        return None

    # 已配置端点：仅在本地缺失 / 超过新鲜度窗口 / 强制时下载，否则复用本地（避免重复拉大文件）
    fresh_enough = (not force) and os.path.exists(dest) and not _file_older_than(dest, days=90)
    if fresh_enough:
        logger.debug("GRACE: local CSV fresh (<90d), skip download: %s", dest)
        return dest

    try:
        timeout = aiohttp.ClientTimeout(total=600)
        async with guarded_session(timeout=timeout) as session:
            async with request_fallback(session, "GET", url, proxy_url=proxy_url) as resp:
                resp.raise_for_status()
                data = await resp.read()
        with open(dest, "wb") as f:
            f.write(data)
        logger.info("GRACE: downloaded CSV -> %s (%d bytes)", dest, len(data))
        return dest
    except Exception as exc:  # noqa: BLE001
        logger.warning("GRACE: download failed: %s; falling back to local CSV if present", exc)
        return dest if os.path.exists(dest) else None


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
