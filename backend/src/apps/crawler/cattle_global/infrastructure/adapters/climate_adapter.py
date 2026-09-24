"""全球气候/海洋指数数据获取适配器。

数据来源：NOAA PSL (Physical Sciences Laboratory), NCEP 等。
下载方式：HTTP 下载 .txt/.dat/.csv 文件 → 解析 → 写入源 DB。

指数覆盖（共 18 表, 40+ 时间序列）：
  ENSO 系列: nino_sst, nino_weekly, oni, roni, soi, mei, tni, pac_warmpool
  太平洋年代际: pdo
  大西洋: nao, tna_tsa, whwp
  极地/平流层: ao_aao, qbo_30, qbo_50 (CPC u30/u50 index files)
  印度洋/非洲: iod, iod_weekly(BOM周度)
  遥相关: teleconn(PNA,WP,EP/NP), ea_wr
  MJO: mjo_vp200
  辐射: olr
  大西洋热带 SST: atl_sst

迁移自 cattle_global/src/climate/fetch_climate.py (1,456 行)。
"""

from __future__ import annotations

import logging
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect
from backend.src.shared.core.ssrf import guarded_session

logger = logging.getLogger(__name__)

SOURCE = "climate"
TIMEOUT = 30

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 指数定义：名称 → (URL, 解析器类型, 表名)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# 字段说明:
#   url        : NOAA/CPC 数据文件地址
#   parser     : 解析器类型 (columnar_txt / fixed_width / skip_html / skip_large)
#   value_col  : 宽格式数据写入的目标列名 (仅宽格式指数需要；默认 "value")。
#                多列单表 (如 qbo 表有 qbo_30/qbo_50 两列，分别来自两个 CPC
#                文件) 需显式指定，以便 UPSERT 时只更新该列、保留其它列。
#   deprecated : 源 URL 已失效 (404) 且暂无替代时标记为 True，adapter 跳过并
#                记录 WARNING，已有数据保留不删除。

CLIMATE_INDICES: list[dict[str, Any]] = [
    # ── ENSO 系列 ──
    {
        "key": "nino_sst",
        "table": "nino_sst",
        "desc": "Niño 1+2/3/3.4/4 SST 月频",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices",
        "parser": "columnar_txt",
    },
    {
        "key": "nino_weekly",
        "table": "nino_weekly",
        "desc": "Niño 1+2/3/3.4/4 SST 周频",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for",
        "parser": "fixed_width",
    },
    {
        "key": "oni",
        "table": "oni",
        "desc": "Oceanic Niño Index 季度",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt",
        "parser": "columnar_txt",
        "columns": ["season", "year", "total", "anom"],
    },
    {
        "key": "roni",
        "table": "roni",
        "desc": "Relative ONI (Niño 3.4 距平 − 热带平均距平, 方差调整)",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt",
        "parser": "columnar_txt",
        "columns": ["season", "year", "anom"],
    },
    {
        "key": "soi",
        "table": "soi",
        "desc": "Southern Oscillation Index 月频",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/soi",
        "parser": "columnar_txt",
        # 该文件含 anomaly 与 standardized 两个宽格式块；末块 (standardized) 覆盖
        # 前块，与既有 soi 数据口径一致。soi_3m 列保留已有数据。
        "value_col": "soi",
    },
    {
        "key": "soi_daily",
        "table": "soi_daily",
        "desc": "SOI 南方涛动指数 日频 (Long Paddock QLD Gov)",
        "url": "https://data.longpaddock.qld.gov.au/SeasonalClimateOutlook/SouthernOscillationIndex/SOIDataFiles/DailySOI1887-1989Base.txt",
        "parser": "daily_soi",
        "value_col": "soi",
    },
    {
        "key": "soi_lp_monthly",
        "table": "soi_lp_monthly",
        "desc": "SOI 南方涛动指数 月度 (Long Paddock QLD Gov, 1887-1989 基准)",
        "url": "https://data.longpaddock.qld.gov.au/SeasonalClimateOutlook/SouthernOscillationIndex/SOIDataFiles/MonthlySOI1887-1989Base.txt",
        "parser": "columnar_txt",
        "value_col": "soi",
    },
    {
        "key": "mei",
        "table": "mei",
        "desc": "Multivariate ENSO Index v2",
        "url": "https://psl.noaa.gov/enso/mei/data/meiv2.data",
        "parser": "columnar_txt",
    },
    {
        "key": "tni",
        "table": "tni",
        "desc": "Trans-Niño Index",
        "url": "https://psl.noaa.gov/data/correlation/tni.data",
        "parser": "columnar_txt",
    },
    # ── 太平洋年代际 ──
    {
        "key": "pdo",
        "table": "pdo",
        "desc": "Pacific Decadal Oscillation",
        "url": "https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat",
        "parser": "columnar_txt",
    },
    # ── 大西洋 ──
    {
        "key": "nao",
        "table": "nao",
        "desc": "North Atlantic Oscillation",
        "url": "https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.nao.monthly.b5001.current.ascii.table",
        "parser": "columnar_txt",
    },
    {
        "key": "tna_tsa",
        "table": "tna_tsa",
        "desc": "Tropical North Atlantic (TNA)",
        "url": "https://psl.noaa.gov/data/correlation/tna.data",
        "parser": "columnar_txt",
        "value_col": "tna",  # tna.data 仅含 TNA 单序列；tsa 列保留已有数据
    },
    {
        "key": "tna_tsa_tsa",
        "table": "tna_tsa",
        "desc": "Tropical South Atlantic (TSA)",
        "url": "https://psl.noaa.gov/data/correlation/tsa.data",
        "parser": "columnar_txt",
        "value_col": "tsa",  # tsa.data 仅含 TSA 单序列；tna 列保留已有数据
    },
    {
        "key": "whwp",
        "table": "whwp",
        "desc": "Western Hemisphere Warm Pool",
        "url": "https://psl.noaa.gov/data/correlation/whwp.data",
        "parser": "columnar_txt",
    },
    # ── 极地/平流层 ──
    {
        "key": "ao_aao",
        "table": "ao_aao",
        "desc": "Arctic + Antarctic Oscillation",
        "url": "https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_ao_index/monthly.ao.index.b50.current.ascii.table",
        "parser": "columnar_txt",
        "value_col": "ao",  # 该文件仅含 AO 月序列；aao 列保留已有数据
    },
    {
        "key": "qbo_30",
        "table": "qbo",
        "desc": "Quasi-Biennial Oscillation 30mb",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/qbo.u30.index",
        "parser": "columnar_txt",
        "value_col": "qbo_30",  # CPC qbo.u30.index 宽格式，ORIGINAL DATA 块
    },
    {
        "key": "qbo_50",
        "table": "qbo",
        "desc": "Quasi-Biennial Oscillation 50mb",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/qbo.u50.index",
        "parser": "columnar_txt",
        "value_col": "qbo_50",  # CPC qbo.u50.index 宽格式，ORIGINAL DATA 块
    },
    # ── 印度洋/非洲 ──
    {
        "key": "iod",
        "table": "iod",
        "desc": "Indian Ocean Dipole",
        # NOAA CPC ERSSTv5 DMI (2025-07): NOAA PSL HadISST1.1 DMI 于 2025-04 停更。
        # 切换至 CPC 持续更新的 ERSSTv5 DMI (基准期 1991-2020)。
        # 长格式: year month WTIO SETIO DMI (5列无表头)。
        # columns 指定 5 列映射: 第 3/4 列为辅助列 _wtio/_setio, 第 5 列 DMI → value。
        "url": "https://www.cpc.ncep.noaa.gov/products/international/ocean_monitoring/IODMI/mnth.ersstv5.clim19912020.dmi_current.txt",
        "parser": "columnar_txt",
        "value_col": "value",
        "columns": ["year", "month", "_wtio", "_setio", "value"],
    },
    {
        "key": "iod_weekly",
        "table": "iod_weekly",
        "desc": "Indian Ocean Dipole Weekly (BOM)",
        # BOM 周度 IOD 指数 (2008-07 至今)，每周一更新
        # CSV 格式: start_date,end_date,value (YYYYMMDD,YYYYMMDD,float)
        "url": "https://www.bom.gov.au/clim_data/IDCK000072/iod_1.txt",
        "parser": "csv_weekly",
    },
    # ── 遥相关 ──
    {
        "key": "teleconn",
        "table": "teleconn",
        "desc": "PNA, WP, EP/NP Teleconnections",
        "url": "https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.pna.monthly.b5001.current.ascii.table",
        "parser": "columnar_txt",
        "value_col": "pna",  # 该文件仅含 PNA 月序列；wp/epnp 列保留已有数据
    },
    {
        "key": "ea_wr",
        "table": "ea_wr",
        "desc": "East Atlantic / Western Russia",
        "url": "https://www.cpc.ncep.noaa.gov/data/teledoc/ea.shtml",
        "parser": "skip_html",
    },
    # ── MJO ──
    {
        "key": "mjo_vp200",
        "table": "mjo_vp200",
        "desc": "VP200 MJO pentad",
        "url": "https://psl.noaa.gov/data/correlation/rmm.74toRealtime.txt",
        "parser": "skip_large",
    },
    # ── 辐射 ──
    {
        "key": "olr",
        "table": "olr",
        "desc": "OLR anomalies",
        "url": "https://psl.noaa.gov/data/correlation/olr.data",
        "parser": "columnar_txt",
    },
    # ── 大西洋热带 SST ──
    {
        "key": "atl_sst",
        "table": "atl_sst",
        "desc": "Atlantic tropical SST",
        "url": "https://psl.noaa.gov/data/correlation/natl.data",
        "parser": "columnar_txt",
        "deprecated": True,  # NOAA PSL 改版后 404，暂无替代 URL，保留已有数据
    },
    # ── P0 新增: AMO / MJO RMM / BOM Niño-3.4 ──
    {
        "key": "amo",
        "table": "amo",
        "desc": "Atlantic Multidecadal Oscillation (NOAA NCEI ERSSTv5, Kaplan SST deprecated)",
        "url": "https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.amo.dat",
        "parser": "columnar_txt",
    },
    {
        "key": "mjo_rmm",
        "table": "romi_daily",
        "desc": "NOAA PSL ROMI daily (Real-time OLR MJO Index; OMI frozen at 2026-06-24, ROMI is near-real-time replacement, same EOF projection)",
        "url": "https://psl.noaa.gov/mjo/mjoindex/romi.cpcolr.1x.txt",
        "parser": "columnar_txt",
        "columns": ["year", "month", "day", "flag", "romi1", "romi2", "amplitude"],
    },
    {
        "key": "nino34_bom",
        "table": "nino34_bom",
        "desc": "Niño-3.4 SST Anomaly (NOAA CPC ERSSTv5, 1991-2020 baseline — same baseline as ONI; BOM URL 404, fallback to CPC monthly, matches BOM ±0.8C El Nino threshold)",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/ersst5.nino.mth.91-20.ascii",
        "parser": "ersst5_nino",
    },
    # ── 全球温度 ──
    {
        "key": "nasa_gistemp",
        "table": "nasa_gistemp",
        "desc": "NASA GISTEMP v4 Global Mean Temperature Anomaly (monthly, 1880-present)",
        "url": "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv",
        "parser": "gistemp_csv",
    },
]

# 跳过类型（HTML 页面或超大数据集，需要特殊处理）
SKIP_PARSERS = {"skip_html", "skip_large"}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 频率感知跳过策略：避免在上游数据未更新时重复下载
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 每个数据源的发布频率决定增量模式下何时应跳过重新下载。
# 规则基于 NOAA/NCEP 等上游机构的已知发布节奏：
#   - daily:        每次增量运行都获取（上游每天更新或接近实时）
#   - weekly:       每 5 天内最多获取一次（如周一更新的 BOM 周度 IOD）
#   - monthly_fast: 同月内，当月 8 日之前跳过（NOAA CPC 约 5-7 日发布）
#   - monthly_slow: 同月内，当月 15 日之前跳过（NOAA PSL 约 10-14 日发布）
#   - monthly_early:同月内，当月 5 日之前跳过（月初快速发布）
#   - quarterly:    同季度内跳过（如 Pac Warm Pool 季频数据）

FREQUENCY_MAP: dict[str, str] = {
    # Daily — always fetch
    "mjo_rmm": "daily",
    "grain_futures": "daily",
    "pasture_weather_daily": "daily",
    "soi_daily": "daily",
    "soi_lp_monthly": "monthly_fast",
    # Weekly — skip if last fetch was < 5 days ago
    "nino_weekly": "weekly",
    "iod_weekly": "weekly",
    "nass_crop_progress": "weekly",
    "cftc_cot": "weekly",
    "nass_pasture_condition": "weekly",
    # Monthly (NOAA CPC fast) — skip if same month and day < 8
    "oni": "monthly_fast",
    "roni": "monthly_fast",
    "soi": "monthly_fast",
    "nino_sst": "monthly_fast",
    "mei": "monthly_fast",
    "iod": "monthly_fast",
    "nao": "monthly_fast",
    "ao_aao": "monthly_fast",
    "teleconn": "monthly_fast",
    "olr": "monthly_fast",
    "atl_sst": "monthly_fast",
    "nino34_bom": "monthly_fast",
    "mjo_vp200": "monthly_fast",
    "ea_wr": "monthly_fast",
    # Monthly (NOAA PSL slow) — skip if same month and day < 15
    "pdo": "monthly_slow",
    "amo": "monthly_slow",
    "tni": "monthly_slow",
    "tna_tsa": "monthly_slow",
    "tna_tsa_tsa": "monthly_slow",
    "whwp": "monthly_slow",
    "qbo_30": "monthly_slow",
    "qbo_50": "monthly_slow",
    "nasa_gistemp": "monthly_slow",
    # Pasture/Weather monthly — skip if same month and day < 5
    "pasture_spei": "monthly_early",
    "pasture_soil_moisture": "monthly_early",
    "pasture_weather_monthly": "monthly_early",
    "us_pdsi_state": "monthly_slow",
    "pasture_drought": "monthly_early",
    # Quarterly — skip if same quarter
    "pac_warmpool": "quarterly",
}


def should_skip(key: str, freq: str, last_fetch_date: datetime, now: datetime) -> bool:
    """判断给定数据源在增量模式下是否应跳过本次获取。

    基于数据源的发布频率和上次获取日期进行启发式判断。
    这不是权威性检查，仅基于时间启发式规则。

    Args:
        key: 数据源标识键（用于日志）。
        freq: FREQUENCY_MAP 中的频率分类。
        last_fetch_date: 上次成功获取的日期时间。
        now: 当前日期时间。

    Returns:
        True 表示应跳过本次获取，False 表示应继续获取。
    """
    if freq == "daily":
        return False  # 永不跳过

    if freq == "weekly":
        days_since = (now - last_fetch_date).days
        if days_since < 5:
            logger.debug("Climate %s: last fetch %d days ago (< 5), skipping (weekly)", key, days_since)
            return True
        return False

    if freq == "monthly_fast":
        if last_fetch_date.year == now.year and last_fetch_date.month == now.month and now.day < 8:
            logger.debug("Climate %s: same month (day=%d < 8), skipping (monthly_fast)", key, now.day)
            return True
        return False

    if freq == "monthly_slow":
        if last_fetch_date.year == now.year and last_fetch_date.month == now.month and now.day < 15:
            logger.debug("Climate %s: same month (day=%d < 15), skipping (monthly_slow)", key, now.day)
            return True
        return False

    if freq == "monthly_early":
        if last_fetch_date.year == now.year and last_fetch_date.month == now.month and now.day < 5:
            logger.debug("Climate %s: same month (day=%d < 5), skipping (monthly_early)", key, now.day)
            return True
        return False

    if freq == "quarterly":
        last_q = (last_fetch_date.month - 1) // 3
        now_q = (now.month - 1) // 3
        if last_fetch_date.year == now.year and last_q == now_q:
            logger.debug("Climate %s: same quarter Q%d, skipping (quarterly)", key, now_q + 1)
            return True
        return False

    return False


# NOAA 缺测占位值集合 (Bug 1: 宽格式解析时跳过这些 sentinel)。
# 真实气候值绝不会精确等于这些量级，故采用精确匹配 (容差 1e-4)。
_CLIMATE_PLACEHOLDERS = frozenset(
    {
        99.99,
        -99.99,
        9.99,
        -9.99,
        9.9,
        -9.9,
        99.9,
        -99.9,
        999.0,
        -999.0,
        999.9,
        -999.9,
        -9999.0,  # HadISST DMI 缺测占位符 (NOAA PSL)
    }
)


async def fetch_climate(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 NOAA/NCEP 下载气候指数数据并写入源 DB。

    逐指数下载 .txt/.dat 文件 → 解析列式数据 → 写入 SQLite。
    增量模式：通过 fetch_state 表跳过已完成的指数。

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态，
    # 否则 7 值 INSERT 会报 "table fetch_state has 6 columns but 7 values were supplied"。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("Climate: migrated fetch_state to add last_data_date column")
    except Exception:
        pass

    timeout = aiohttp.ClientTimeout(total=TIMEOUT)

    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        async with guarded_session(timeout=timeout, headers=headers) as session:
            for idx in CLIMATE_INDICES:
                key = idx["key"]
                table_name = idx["table"]

                if idx["parser"] in SKIP_PARSERS:
                    logger.debug("Climate %s: skip (parser=%s)", key, idx["parser"])
                    total_skipped += 1
                    continue

                # Bug 2: 已弃用源 (404 且无替代) —— 跳过并记录 WARNING，保留已有数据
                if idx.get("deprecated"):
                    logger.warning(
                        "Climate %s: source deprecated (url=%s), skipping; existing data preserved",
                        key,
                        idx["url"],
                    )
                    total_skipped += 1
                    continue

                # ── 频率感知跳过策略（仅增量模式）──
                # 基于数据源发布频率和上次获取日期，跳过上游数据尚未更新的源。
                # full_refresh 模式不使用此逻辑。
                if not full_refresh:
                    freq = FREQUENCY_MAP.get(key)
                    if freq is not None:
                        # 读取上次获取时记录的数据日期
                        cur = conn.execute(
                            "SELECT last_data_date FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                            (SOURCE, key, "latest"),
                        )
                        row = cur.fetchone()
                        if row and row[0]:
                            try:
                                last_date = datetime.strptime(row[0], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                            except ValueError:
                                # 尝试 YYYY-MM 格式
                                try:
                                    last_date = datetime.strptime(row[0], "%Y-%m").replace(tzinfo=timezone.utc)
                                except ValueError:
                                    last_date = None

                            if last_date is not None:
                                now = datetime.now(timezone.utc)
                                if should_skip(key, freq, last_date, now):
                                    total_skipped += 1
                                    continue

                logger.info("Climate: fetching %s (%s)", key, idx["desc"])
                url = idx["url"]

                try:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            logger.warning("Climate %s: HTTP %d", key, resp.status)
                            total_errors += 1
                            continue

                        text = await resp.text()

                    # 解析文本数据 (Bug 1: 自动检测宽/长格式)
                    parser = idx.get("parser", "columnar_txt")
                    if parser == "fixed_width":
                        rows = _parse_wksst_fixed_width(text, key)
                    elif parser == "csv_weekly":
                        rows = _parse_csv_weekly(text, key)
                    elif parser == "gistemp_csv":
                        rows = _parse_gistemp_csv(text, key)
                    elif parser == "daily_soi":
                        rows = _parse_daily_soi(text, key)
                    elif parser == "ersst5_nino":
                        rows = _parse_ersst5_nino(text)
                    else:
                        rows = _parse_columnar_txt(
                            text,
                            key,
                            idx.get("value_col", "value"),
                            idx.get("columns"),
                        )

                    if not rows:
                        logger.warning("Climate %s: no data parsed — NOT marking as completed", key)
                        # 确保表结构存在（防止表从未创建），但不标记 fetch_state 为已完成，
                        # 以便后续重试时能再次尝试抓取数据。
                        _ensure_climate_table_empty(conn, table_name)
                        conn.commit()
                        continue

                    # 确保表存在
                    _ensure_climate_table(conn, table_name, rows[0])

                    # 写入数据 (Bug 3: UPSERT 覆盖最新值)
                    count = _insert_climate_rows(conn, table_name, rows)
                    # 提取最新数据日期 —— 取"日期最大的那一行的完整 year/month/day"，
                    # 而非各列独立取 max 再拼接（后者对全量日度数据会拼出不存在的日期，
                    # 如 2026-12-31，进而误导增量跳过逻辑）。
                    last_data_date = ""
                    try:
                        max_dt = None
                        for r in rows:
                            y = r.get("year")
                            m = r.get("month")
                            d = r.get("day")
                            if y is None or m is None:
                                continue
                            try:
                                _dt = datetime(
                                    int(float(y)),
                                    int(float(m)),
                                    int(float(d)) if d is not None else 1,
                                )
                            except (ValueError, TypeError):
                                continue
                            if max_dt is None or _dt > max_dt:
                                max_dt = _dt
                        if max_dt is not None:
                            last_data_date = max_dt.strftime("%Y-%m-%d")
                    except Exception:
                        last_data_date = ""
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'),?)",
                        (SOURCE, key, "latest", count, last_data_date),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("Climate %s: done, %d rows", key, count)

                except Exception as exc:
                    logger.error("Climate %s: %s", key, exc)
                    total_errors += 1

    finally:
        try:
            _last = get_last_date(conn, "nino_sst", "year")
            record_fetch_meta(conn, "climate", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        try:
            # 每次气候采集后重建 MJO 合并表 (OMI 权威历史 + ROMI 近实时扩展)
            # 合并函数内部 DROP+CREATE mjo_rmm，破坏性写入前备份
            backup_db(source_db_path, "climate_mjo_merge")
            _merge_mjo_rmm(conn)
        except Exception:
            logger.exception("MJO merge (mjo_rmm) failed")
        conn.close()

    logger.info(
        "Climate fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 文本解析器
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _is_placeholder(value: float) -> bool:
    """判断数值是否为 NOAA 缺测占位符 (99.99 / -999.0 等) 或极端异常值。

    真实气候值不会精确等于这些 sentinel 量级，故用容差 1e-4 的精确比较，
    不会误伤真实观测。同时过滤绝对值 > 10000 的极端异常值，防止数据文件
    中未预料到的异常占位符污染数据库。
    """
    if abs(value) > 10000:
        return True
    return any(abs(value - sentinel) < 1e-4 for sentinel in _CLIMATE_PLACEHOLDERS)


# 数值 token 正则：匹配 float 或整数（float 优先，避免把 "-999.9" 拆成 "-999" 和 ".9"）
_NUM_TOKEN_RE = re.compile(r"-?\d+\.\d+|-?\d+")


def _split_wide_tokens(line: str) -> list[str]:
    """按空白拆分宽格式数据行，并兼容 CPC 占位符粘连缺陷。

    CPC 部分文件在缺测占位符序列处丢失分隔空格（如 soi 的
    ``-2.4-999.9-999.9-999.9-999.9-999.9``，或全占位符行
    ``2027-999.9-999.9-...``），普通 ``line.split()`` 后 token 数不足，
    导致 ``_is_wide_data_line`` 判定失败、整行被丢弃（soi 的 2026 行因此
    丢失 2026-07 真实值）。

    对无法 ``float()`` 的粘连 token，改用数值正则完整提取；仅当 token
    能被无遗漏地分解为数值序列时才接受（如 ``-19.9`` 本身是合法 float，
    不会被拆解，避免误伤真实观测）。

    Args:
        line: 原始文本行。

    Returns:
        拆分后的数值 token 列表；若某 token 既非数值也无法安全分解，
        返回空列表（调用方据此判定该行不是宽格式数据行）。
    """
    tokens: list[str] = []
    for token in line.split():
        try:
            float(token)
            tokens.append(token)
            continue
        except ValueError:
            pass
        sub = _NUM_TOKEN_RE.findall(token)
        if not sub or "".join(sub) != token:
            return []
        tokens.extend(sub)
    return tokens


def _is_wide_data_line(parts: list[str]) -> bool:
    """检测 NOAA *宽格式* 月度数据行。

    宽格式行形如 ``<4位年份> <1月> <2月> ... <12月>``，即 4 位年份后紧跟
    至少 1 个数值（允许当前年份不足 12 个月，如 ao_aao/nao 的 2026 行仅有
    1-7 月；也允许 CPC 缺分隔符、需要 ``_split_wide_tokens`` 拆解的行）。
    表头行 (如 "Year Jan Feb ...")、年份范围行 (如 "1948 2026") 不满足条件。

    ⚠️ 这是**行级**谓词，故意宽松 —— 长格式行 (``year month value``，如
    "2024 1 26.5") 同样能满足它。**判断整份文件是否宽格式必须用**
    :func:`_is_wide_document`，不能用「任意一行通过本谓词」：那正是
    2026-09-24 修掉的真实缺陷 —— soi/oni 这类长格式文件被整份误路由到
    宽格式解析，每行产出两条错位记录（见 ``_is_wide_document`` 的说明）。
    """
    if len(parts) < 2:
        return False
    if not re.fullmatch(r"\d{4}", parts[0]):
        return False
    year = int(parts[0])
    if year < 1800 or year > 2100:
        return False
    # 年份范围行（如 "1948 2026"）：第二个 token 是比首列更大的 4 位年份。
    # 放宽成「年份 + ≥1 个数值」后，这类元信息行会被当成数据行，产出一条
    # year=1948 / month=1 / value=2026 的垃圾记录。
    if len(parts) == 2 and re.fullmatch(r"\d{4}", parts[1]) and int(parts[1]) > year:
        return False
    try:
        for token in parts[1:13]:
            float(token)
    except ValueError:
        return False
    return True


# NOAA 宽格式文件的表头固定列出月份名（"YEAR JAN FEB ... DEC"）
_MONTH_NAME_TOKENS = frozenset({"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"})


def _is_wide_document(text: str) -> bool:
    """整份文本是否应按宽格式解析（需要**强证据**，避免误路由）。

    两类证据任一成立即判为宽格式：

    1. 存在一行「4 位年份 + ≥12 个数值」—— 无歧义的宽格式行（≥13 token）；
    2. 某行里出现 ≥6 个月份名 —— NOAA 宽格式文件的固定表头形态。

    为什么不能沿用「任意一行满足 ``_is_wide_data_line``」：该谓词为兼容
    「当前年份不足 12 个月」而放宽到「年份 + ≥1 个数值」，于是长格式行
    ``2024 1 26.5`` 也满足它，整份长格式文件会被误判为宽格式 —— 表现为
    月份错位 + 记录数翻倍（soi / oni 受影响，2026-09-24 修）。

    已知局限：仅含「部分年份」的宽格式文件（既无完整年份行、也无月份名
    表头）无法自动识别。NOAA 实际下发的宽格式文件（pdo/qbo/tni/nao/soi…）
    都带完整年份区块或月份名表头，实践中不出现；若将来出现，应在调用侧
    显式指定解析器，而不是继续放宽这里的判据。
    """
    lines = text.split("\n")
    for line in lines:
        parts = _split_wide_tokens(line)
        if len(parts) >= 13 and _is_wide_data_line(parts):
            return True
    for line in lines:
        if line.lstrip().startswith(("#", "-")):
            continue
        tokens = {t.strip(".,").lower() for t in line.split()}
        if len(tokens & _MONTH_NAME_TOKENS) >= 6:
            return True
    return False


def _parse_wide_txt(text: str, value_col: str) -> list[dict[str, Any]]:
    """解析 NOAA 宽格式月度数据，unpivot 为长格式记录。

    每个 ``<year> <m1> ... <m12>`` 行被展开为 12 条 ``{year, month,
    value_col}`` 记录；缺测 sentinel (99.99 / -999.0 等) 被跳过，确保
    placeholder 月份永不入库。

    注意：对于包含多个宽格式数据块的文件（如 CPC QBO 的 ORIGINAL /
    ANOMALY / STANDARDIZED），此函数会解析所有块，后出现的块会通过
    UPSERT 覆盖前面的块。对于需要仅取第一块的场景，使用
    ``_parse_wide_txt_first_block``。

    Args:
        text: NOAA 原始文本内容。
        value_col: 月度值写入的目标列名 (如 "value" / "qbo_30" / "tna")。

    Returns:
        解析后的行字典列表 (每条真实观测一行)。
    """
    rows: list[dict[str, Any]] = []
    for line in text.split("\n"):
        parts = _split_wide_tokens(line)
        if not _is_wide_data_line(parts):
            continue
        year = int(parts[0])
        # 允许当前年份不足 12 个月（如 ao_aao/nao 的 2026 行仅 1-7 月）
        for month in range(1, min(13, len(parts))):
            try:
                value = float(parts[month])
            except (ValueError, IndexError):
                continue
            if _is_placeholder(value):
                continue
            rows.append({"year": year, "month": month, value_col: value})
    return rows


def _parse_wide_txt_first_block(text: str, value_col: str) -> list[dict[str, Any]]:
    """解析 NOAA 宽格式月度数据的**第一个**连续数据块。

    与 ``_parse_wide_txt`` 不同，此函数在遇到第一个数据块结束（数据行之后
    出现非数据行）时立即停止解析，忽略后续的 ANOMALY / STANDARDIZED 等区块。

    适用于 CPC 多区块文件（如 qbo.u30.index / qbo.u50.index），这些文件
    包含 ORIGINAL DATA、ANOMALY、STANDARDIZED DATA 三个宽格式区块，我们
    只需要第一个（ORIGINAL DATA）。

    Args:
        text: NOAA 原始文本内容。
        value_col: 月度值写入的目标列名。

    Returns:
        解析后的行字典列表 (每条真实观测一行)。
    """
    rows: list[dict[str, Any]] = []
    seen_data = False
    for line in text.split("\n"):
        parts = _split_wide_tokens(line)
        is_data = _is_wide_data_line(parts)
        if is_data:
            seen_data = True
            year = int(parts[0])
            # 允许当前年份不足 12 个月
            for month in range(1, min(13, len(parts))):
                try:
                    value = float(parts[month])
                except (ValueError, IndexError):
                    continue
                if _is_placeholder(value):
                    continue
                rows.append({"year": year, "month": month, value_col: value})
        elif seen_data:
            # 第一个数据块结束：后续的 ANOMALY / STANDARDIZED 等区块忽略
            break
    return rows


def _parse_nino_sst(text: str) -> list[dict[str, Any]]:
    """解析 NOAA CPC sstoi.indices 文件（Niño 1+2/3/4/3.4 SST 月频）。

    文件格式为长格式，每行 10 列::

        YR MON  NINO1+2   ANOM   NINO3    ANOM   NINO4    ANOM NINO3.4    ANOM

    注意：文件中列顺序为 NINO1+2, NINO3, NINO4, NINO3.4（NINO4 在 NINO3.4 之前），
    与表列顺序 (nino12, nino3, nino34, nino4) 不同，必须按位置精确映射。
    通用表头解析器因所有 ANOM 列映射到同一个 ``"anomaly"`` 键而导致列冲突，
    故需要此专用解析器。

    Args:
        text: sstoi.indices 原始文本。

    Returns:
        解析后的行列表，每行包含 year, month, nino12, nino12_anom, nino3,
        nino3_anom, nino34, nino34_anom, nino4, nino4_anom。
    """
    rows: list[dict[str, Any]] = []
    for line in text.split("\n"):
        parts = line.split()
        if len(parts) < 10:
            continue
        # 跳过非数据行（表头、注释等）
        if not re.fullmatch(r"\d{4}", parts[0]):
            continue
        year = int(parts[0])
        if year < 1800 or year > 2100:
            continue
        month_str = parts[1]
        if not re.fullmatch(r"\d{1,2}", month_str):
            continue
        month = int(month_str)
        if not (1 <= month <= 12):
            continue
        # 按位置映射: NINO1+2, ANOM, NINO3, ANOM, NINO4, ANOM, NINO3.4, ANOM
        try:
            nino12 = float(parts[2])
            nino12_anom = float(parts[3])
            nino3 = float(parts[4])
            nino3_anom = float(parts[5])
            nino4 = float(parts[6])
            nino4_anom = float(parts[7])
            nino34 = float(parts[8])
            nino34_anom = float(parts[9])
        except (ValueError, IndexError):
            continue
        # 跳过全缺测行
        if _is_placeholder(nino12) and _is_placeholder(nino12_anom):
            continue
        rows.append(
            {
                "year": year,
                "month": month,
                "nino12": nino12,
                "nino12_anom": nino12_anom,
                "nino3": nino3,
                "nino3_anom": nino3_anom,
                "nino34": nino34,
                "nino34_anom": nino34_anom,
                "nino4": nino4,
                "nino4_anom": nino4_anom,
            }
        )
    return rows


def _parse_ersst5_nino(text: str) -> list[dict[str, Any]]:
    """解析 NOAA CPC ERSSTv5 Niño 指数月频文件 (ersst5.nino.mth.91-20.ascii)。

    修复 nino34_bom 数据口径 bug：原 URL (NOAA PSL nina34.data) 返回的是
    **绝对 SST**（24~29°C），而表/前端语义为 Niño-3.4 SST **距平**，导致 BOM
    相位判定 (>= +0.8) 恒为 El Niño。本解析器取 NINO3.4 列的 ANOM 值。

    ERSSTv5、1991-2020 基线 —— 与 ONI 完全同源同基线，数值与 BOM 官方
    Niño-3.4 距平（同样 1991-2020 基线）高度一致，可直接用于 BOM 判定
    （El Niño 阈值 >= +0.8°C）。

    文件格式（空格分隔，每行一条月观测，表头为注释行）::

        YR MON  NINO1+2  ANOM   NINO3    ANOM   NINO4    ANOM NINO3.4    ANOM
        1950   1   23.01   -1.55   23.56   -2.10   26.94   -1.38   24.55   -1.99

    NINO3.4 的 ANOM 位于第 10 列（索引 9）。

    Args:
        text: ersst5.nino.mth.91-20.ascii 原始文本。

    Returns:
        解析后的行列表，每行 {year, month, value}（value 为 NINO3.4 ANOM）。
    """
    rows: list[dict[str, Any]] = []
    for line in text.split("\n"):
        parts = line.split()
        # 数据行固定 10 列：YR MON NINO1+2 ANOM NINO3 ANOM NINO4 ANOM NINO3.4 ANOM
        if len(parts) < 10:
            continue
        # 跳过表头/注释行（首列非 4 位年份）
        if not re.fullmatch(r"\d{4}", parts[0]):
            continue
        year = int(parts[0])
        if year < 1800 or year > 2100:
            continue
        month_str = parts[1]
        if not re.fullmatch(r"\d{1,2}", month_str):
            continue
        month = int(month_str)
        if not (1 <= month <= 12):
            continue
        try:
            nino34_anom = float(parts[9])
        except (ValueError, IndexError):
            continue
        if _is_placeholder(nino34_anom):
            continue
        rows.append({"year": year, "month": month, "value": nino34_anom})
    return rows


def _parse_wksst_fixed_width(text: str, source_key: str) -> list[dict[str, Any]]:
    """解析 NOAA CPC wksst 固定宽度格式 (Fortran 格式) 周度 Niño SST 数据。

    适用于 wksst8110.for (1981-2010 基线) 和 wksst9120.for (1991-2020 基线)。
    两个文件的列布局完全一致，仅在起始日期和基线期上不同。

    Fortran 固定宽度列布局::

        列  1- 9: 日期  DDMMMYYYY (如 02SEP1981)
        列 11-16: Nino1+2 SST   (F5.1, 如 " 20.6")
        列 17-20: Nino1+2 SSTA  (F4.1, 如 "-0.1")
        列 23-27: Nino3 SST     (F5.1)
        列 28-31: Nino3 SSTA    (F4.1)
        列 33-37: Nino34 SST    (F5.1)
        列 38-41: Nino34 SSTA   (F4.1)
        列 43-47: Nino4 SST     (F5.1)
        列 48-51: Nino4 SSTA    (F4.1)

    当 SSTA 为负值时，负号会紧贴 SST 值，产生 "20.6-0.1" 的外观，
    这是 Fortran F5.1/F4.1 格式的正常行为。必须按固定列位置切片，
    不能按空格分隔。

    Args:
        text: wksst*.for 原始文本内容。
        source_key: 指数 key (用于日志)。

    Returns:
        解析后的行列表，每行包含 year, month, day, nino12, nino12_anom,
        nino3, nino3_anom, nino34, nino34_anom, nino4, nino4_anom。
    """
    # 月份缩写 → 数字映射
    _MONTH_MAP: dict[str, int] = {
        "JAN": 1,
        "FEB": 2,
        "MAR": 3,
        "APR": 4,
        "MAY": 5,
        "JUN": 6,
        "JUL": 7,
        "AUG": 8,
        "SEP": 9,
        "OCT": 10,
        "NOV": 11,
        "DEC": 12,
    }

    rows: list[dict[str, Any]] = []

    for line in text.split("\n"):
        # 数据行至少有 50 个字符 (日期9 + 4×(SST5+SSTA4) + 分隔空格)
        # 检测日期: DDMMMYYYY 格式，可能前导 1 个空格
        # 行长度必须 >= 51 (含前导空格) 或 >= 50 (无前导空格)
        if len(line) < 50:
            continue

        # 定位日期起始位置: 前导空格可有可无，找到第一个数字开始处
        date_start = 0
        if line[0] == " ":
            date_start = 1
            if len(line) < 51:  # 有前导空格时需要至少 51 字符
                continue

        # 验证日期格式 DDMMMYYYY
        ds = date_start
        if not (line[ds : ds + 2].isdigit() and line[ds + 2 : ds + 5].isalpha() and line[ds + 5 : ds + 9].isdigit()):
            continue

        # ── 日期解析 ──
        day_str = line[ds : ds + 2]
        mon_str = line[ds + 2 : ds + 5].upper()
        year_str = line[ds + 5 : ds + 9]

        month = _MONTH_MAP.get(mon_str)
        if month is None:
            continue
        try:
            day = int(day_str)
            year = int(year_str)
        except ValueError:
            continue
        if year < 1800 or year > 2100:
            continue
        if not (1 <= day <= 31):
            continue

        # ── 各区域 SST / SSTA 按固定列切片 ──
        # Fortran F5.1 (SST, 5字符含前导空格) + F4.1 (SSTA, 4字符含符号)
        # 实际列布局 (已验证 NOAA wksst8110.for / wksst9120.for):
        #   日期: off+0 ~ off+8 (DDMMMYYYY, 9字符)
        #   Nino1+2 SST:  off+13 ~ off+17  (F5.1, 如 " 20.6")
        #   Nino1+2 SSTA: off+18 ~ off+21  (F4.1, 如 "-0.1" / " 0.0")
        #   Nino3 SST:    off+26 ~ off+30
        #   Nino3 SSTA:   off+31 ~ off+34
        #   Nino34 SST:   off+39 ~ off+43
        #   Nino34 SSTA:  off+44 ~ off+47
        #   Nino4 SST:    off+52 ~ off+56
        #   Nino4 SSTA:   off+57 ~ off+60
        # 其中 off = date_start (0 或 1，取决于是否有前导空格)
        off = date_start
        try:
            nino12 = float(line[off + 13 : off + 18])
            nino12_anom = float(line[off + 18 : off + 22])
            nino3 = float(line[off + 26 : off + 31])
            nino3_anom = float(line[off + 31 : off + 35])
            nino34 = float(line[off + 39 : off + 44])
            nino34_anom = float(line[off + 44 : off + 48])
            nino4 = float(line[off + 52 : off + 57])
            nino4_anom = float(line[off + 57 : off + 61])
        except (ValueError, IndexError):
            continue

        # 跳过全缺测行
        if (
            _is_placeholder(nino12)
            and _is_placeholder(nino12_anom)
            and _is_placeholder(nino3)
            and _is_placeholder(nino3_anom)
        ):
            continue

        rows.append(
            {
                "year": year,
                "month": month,
                "day": day,
                "nino12": nino12,
                "nino12_anom": nino12_anom,
                "nino3": nino3,
                "nino3_anom": nino3_anom,
                "nino34": nino34,
                "nino34_anom": nino34_anom,
                "nino4": nino4,
                "nino4_anom": nino4_anom,
            }
        )

    logger.info("Climate %s: parsed %d weekly rows from fixed-width format", source_key, len(rows))
    return rows


def _parse_columnar_txt(
    text: str, source_key: str, value_col: str = "value", columns: list[str] | None = None
) -> list[dict[str, Any]]:
    """解析 NOAA 列式文本数据（空格/制表符分隔）。

    支持两种布局：

      * **长格式**: ``YR MON val1 val2 ...`` (每行一条观测)。解析逻辑保持
        原状不变，适用于 oni / soi 等。
      * **宽格式**: ``<year> <Jan> <Feb> ... <Dec>`` (每年一行 12 个月值)。
        自动检测后 unpivot 为 12 条 ``{year, month, value}`` 记录，并丢弃
        99.99 / -999.0 等缺测占位符。受影响指数: pdo / qbo / tni，以及
        nao / tna / whwp / olr / mei / teleconn / ao_aao / nino_sst 等
        同样为宽格式的指数。

    宽格式自动检测条件：某数据行以 4 位年份开头且其后紧跟 12 个数值。长格式
    解析逻辑 (含表头识别) 完全保留不变。

    对于 CPC 多区块文件 (qbo_30 / qbo_50)，仅解析第一个数据块 (ORIGINAL DATA)，
    避免后续 ANOMALY / STANDARDIZED 区块覆盖原始值。

    Args:
        text: NOAA 原始文本内容。
        source_key: 指数 key (用于日志)。
        value_col: 宽格式值写入的目标列名。

    Returns:
        解析后的行字典列表。
    """
    # nino_sst 使用专用解析器：sstoi.indices 列顺序 (NINO1+2, NINO3, NINO4,
    # NINO3.4) 与表列顺序 (nino12, nino3, nino34, nino4) 不同，且 4 个 ANOM
    # 列在通用表头解析器中会映射到同一个 "anomaly" 键导致列冲突。
    if source_key == "nino_sst":
        return _parse_nino_sst(text)

    # ── Bug 1: 宽格式自动检测 ──
    # 需要「强证据」才整文件按宽格式解析（≥13 token 的宽行，或月份名表头）。
    # ⚠️ 早期实现是「任意一行满足 _is_wide_data_line 即判宽格式」，而该谓词
    # 为兼容「当前年份不足 12 个月」已放宽——于是长格式行 "2024 1 26.5" 也
    # 满足，soi/oni 这类长格式文件被整份误路由到宽格式解析（月份错位、条数
    # 翻倍）。2026-09-24 改为文件级强证据判定。
    # CPC 多区块文件（如 QBO 的 ORIGINAL / ANOMALY / STANDARDIZED）
    # 仅取第一个数据块，避免 ANOMALY/STANDARDIZED 覆盖 ORIGINAL 值。
    if _is_wide_document(text):
        if source_key in ("qbo_30", "qbo_50"):
            return _parse_wide_txt_first_block(text, value_col)
        return _parse_wide_txt(text, value_col)

    # ── 长格式解析 (原有逻辑，保持不变) ──
    lines = text.strip().split("\n")
    rows = []

    # 找到表头行（包含年份列的行）
    # 但如果 columns 参数显式指定，强制跳过表头检测（RONI 等自定义列名场景）
    if columns is not None:
        header_cols = list(columns)
        header_idx = -1
        data_start = 0
        # 跳过表头行（如果首行包含 YR/YEAR/Year）
        if re.search(r"(YR|YEAR|year|Year)[\s,]", lines[0]) if lines else False:
            data_start = 1
    else:
        header_idx = -1
        for i, line in enumerate(lines):
            # 兼容 Long Paddock 表头 "Year Month SOI"（首字母大写）
            if re.search(r"(YR|YEAR|year|Year)[\s,]", line):
                header_idx = i
                break

        if header_idx < 0:
            header_cols = ["year", "month", "value"]
            data_start = 0
        else:
            header_cols = _parse_header_line(lines[header_idx])
            data_start = header_idx + 1

    for line in lines[data_start:]:
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue

        parts = line.split()
        if len(parts) < 2:
            continue

        # 跳过非数字开头的行（注释/说明文字），如 ERSSTv5 AMO 文件头部
        if data_start == 0 and not parts[0].replace(".", "").replace("-", "").isdigit():
            continue

        row: dict[str, Any] = {}
        for j, col in enumerate(header_cols):
            if j < len(parts):
                val = parts[j]
                try:
                    row[col] = float(val)
                except ValueError:
                    row[col] = val
            else:
                row[col] = None

        if row:
            rows.append(row)

    return rows


def _parse_csv_weekly(text: str, key: str) -> list[dict]:
    """解析 BOM 周度 IOD CSV 格式。

    CSV 格式: start_date,end_date,value
    例如: 20080728,20080803,0.01

    返回: [{year, month, day, week_start, week_end, value}, ...]
    以 end_date 的年月日作为主时间字段。
    """
    rows = []
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(",")
        if len(parts) < 3:
            continue
        try:
            start_str = parts[0].strip()
            end_str = parts[1].strip()
            val = float(parts[2].strip())
        except (ValueError, IndexError):
            continue

        # 解析 end_date (YYYYMMDD)
        if len(end_str) != 8 or not end_str.isdigit():
            continue
        year = int(end_str[0:4])
        month = int(end_str[4:6])
        day = int(end_str[6:8])

        rows.append(
            {
                "year": year,
                "month": month,
                "day": day,
                "week_start": start_str,
                "week_end": end_str,
                "value": val,
            }
        )

    logger.info("Climate %s: parsed %d weekly rows from CSV", key, len(rows))
    return rows


def _parse_gistemp_csv(text: str, key: str) -> list[dict[str, Any]]:
    """解析 NASA GISTEMP v4 CSV 格式。

    CSV 格式 (GLB.Ts+dSST.csv):
      第一行: 表头 "Year,Jan,Feb,...,Dec,J-D,D-N,..."
      后续行: "1880,-0.17,-0.24,...,-0.11,-0.19,-0.18,..."

    我们只提取 Year + 12 个月份的 J-D (January-December) 均值列，
    忽略 D-N (DJF-N) 季节列。

    返回: [{year, month, value}, ...]，每月一行。
    """
    import csv
    import io as _io

    rows: list[dict[str, Any]] = []
    reader = csv.reader(_io.StringIO(text))

    # 找到表头行（以 "Year" 开头）
    header = None
    for line in reader:
        if line and line[0].strip() == "Year":
            header = [h.strip() for h in line]
            break

    if not header:
        logger.warning("Climate %s: could not find GISTEMP header row", key)
        return rows

    # 月份列名映射: Jan→1, Feb→2, ...
    month_map = {
        "Jan": 1,
        "Feb": 2,
        "Mar": 3,
        "Apr": 4,
        "May": 5,
        "Jun": 6,
        "Jul": 7,
        "Aug": 8,
        "Sep": 9,
        "Oct": 10,
        "Nov": 11,
        "Dec": 12,
    }

    # 找到各月份的列索引
    month_cols: dict[int, int] = {}
    for i, h in enumerate(header):
        if h in month_map:
            month_cols[i] = month_map[h]

    if not month_cols:
        logger.warning("Climate %s: no month columns found in GISTEMP header: %s", key, header)
        return rows

    # 解析数据行
    for line in reader:
        if not line or len(line) < 2:
            continue
        try:
            year = int(line[0].strip())
        except (ValueError, IndexError):
            continue

        for col_idx, month in month_cols.items():
            if col_idx >= len(line):
                continue
            val_str = line[col_idx].strip()
            if not val_str or val_str in ("***", "****", "NaN", ""):
                continue
            try:
                value = float(val_str)
            except ValueError:
                continue

            rows.append({"year": year, "month": month, "value": value})

    logger.info("Climate %s: parsed %d monthly rows from GISTEMP CSV", key, len(rows))
    return rows


def _parse_daily_soi(text: str, source_key: str) -> list[dict[str, Any]]:
    """解析 Long Paddock (QLD Gov) 日频 SOI 文本。

    文件格式 (DailySOI1887-1989Base.txt，首行表头、无注释行)::

        Year Day  Tahiti  Darwin     SOI
        1991 157 1010.74 1010.90  -10.21
        ...
        2026 216 1014.63 1015.10  -12.69

    其中 ``Day`` 是**儒略日**（Julian day of year, 1-366），需按年份换算为
    月/日。标准库 ``datetime(year, 1, 1) + timedelta(days=julian_day - 1)``
    会自动处理闰年；非法日期（如平年 366 日）会抛 ``ValueError`` 而被跳过。

    通用 ``_parse_columnar_txt`` 无法正确处理儒略日（会把 157 当 day 列、
    month 缺失），故需此专用解析器。

    Args:
        text: Long Paddock SOI 原始文本内容。
        source_key: 指数 key (用于日志)。

    Returns:
        解析后的行列表，每行包含 year, month, day, soi, tahiti, darwin。
        ``soi`` 为 value_col 目标列名，与现有 soi 月频表列一致；tahiti/darwin
        为附加列（建表时自动创建）。
    """
    rows: list[dict[str, Any]] = []
    for line in text.split("\n"):
        parts = line.split()
        if len(parts) < 5:
            continue
        # 跳过表头（含 "Year"）与非数据行
        if not re.fullmatch(r"\d{4}", parts[0]):
            continue
        try:
            year = int(parts[0])
            julian_day = int(parts[1])
            tahiti = float(parts[2])
            darwin = float(parts[3])
            soi = float(parts[4])
        except (ValueError, IndexError):
            continue
        # 校验范围：year 1800-2100, julian_day 1-366
        if year < 1800 or year > 2100:
            continue
        if not (1 <= julian_day <= 366):
            continue
        # 儒略日 → 月/日（标准库自动处理闰年）。
        # 注意：datetime + timedelta 对平年 366 日不会抛异常，而是自动 rollover
        # 到次年 1 月 1 日；因此额外校验换算后年份与原年份一致，跳过非法日期。
        try:
            dt = datetime(year, 1, 1) + timedelta(days=julian_day - 1)
        except ValueError:
            continue
        if dt.year != year:
            continue  # 儒略日超出当年天数（如平年 366 日），跳过
        # 过滤缺测占位符（99.99 / -999.0 等）
        if _is_placeholder(soi):
            continue
        rows.append(
            {
                "year": year,
                "month": dt.month,
                "day": dt.day,
                "soi": soi,
                "tahiti": tahiti,
                "darwin": darwin,
            }
        )

    logger.info("Climate %s: parsed %d daily SOI rows", source_key, len(rows))
    return rows


def _parse_header_line(line: str) -> list[str]:
    """解析表头行，生成列名。"""
    parts = line.split()
    # 常见别名映射
    aliases = {
        "YR": "year",
        "YEAR": "year",
        "year": "year",
        "MON": "month",
        "MONTH": "month",
        "month": "month",
        "NINO1+2": "nino12",
        "NINO3": "nino3",
        "NINO3.4": "nino34",
        "NINO4": "nino4",
        "ANOM": "anom",
        "VALUE": "value",
        "INDEX": "index",
        "PDO": "pdo",
        "AMO": "amo",
        "NAO": "nao",
        "SOI": "soi",
        "MEI": "mei",
        "ONI": "oni",
        "TNI": "tni",
        "BEST": "best",
        "ESPI": "espi",
        "NP": "np",
        "NOI": "noi",
        "CAR": "car",
        "AMM": "amm",
        "TNA": "tna",
        "TSA": "tsa",
        "WHWP": "whwp",
        "AO": "ao",
        "AAO": "aao",
        "QBO": "qbo",
        "DMI": "dmi",
        "IOD": "iod",
        "PNA": "pna",
        "WP": "wp",
        "EP": "ep",
        "OLR": "olr",
        "RMM1": "rmm1",
        "RMM2": "rmm2",
        "PHASE": "phase",
        "AMPLITUDE": "amplitude",
        "DAY": "day",
        "NATL": "natl",
        "SATL": "satl",
        "TROP": "trop",
    }
    cols = []
    for p in parts:
        p_clean = p.strip().rstrip(".,;:").upper()
        cols.append(aliases.get(p_clean, p_clean.lower().replace(".", "_").replace("+", "_")))
    return cols


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _ensure_climate_table_empty(conn: sqlite3.Connection, table_name: str) -> None:
    """确保气候指数表存在（无样本行时的最小建表）。

    当数据源返回空数据时，我们无法从样本行推断列类型，因此创建一个
    最小表结构（year, month, value），后续成功抓取时 _ensure_climate_table
    会检测到表已存在并跳过重建。

    Args:
        conn: SQLite 连接。
        table_name: 目标表名。
    """
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = [
        '"id" INTEGER PRIMARY KEY AUTOINCREMENT',
        '"year" REAL',
        '"month" REAL',
        '"value" REAL',
        'UNIQUE("year", "month")',
    ]
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()
    logger.info("Climate: created empty table %s (no data yet)", table_name)


def _ensure_climate_table(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    """确保气候指数表存在。

    建表约定：``id`` 自增主键 + 各数据列 + ``UNIQUE(year, month)``，以支持
    ``INSERT ... ON CONFLICT`` 增量更新 (Bug 3)。已存在的表不重建。

    Args:
        conn: SQLite 连接。
        table_name: 目标表名。
        sample: 样本行，用于推断列类型。
    """
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = ['"id" INTEGER PRIMARY KEY AUTOINCREMENT']
    for key, val in sample.items():
        if key in ("id", "row_hash"):
            continue
        if isinstance(val, (int, float)):
            col_defs.append(f'"{key}" REAL')
        else:
            col_defs.append(f'"{key}" TEXT')

    # Bug 3: 确保 year+month(+day) 上有唯一约束，支持 UPSERT 增量覆盖
    # 日度数据（含 day 列）使用 (year, month, day) 去重，避免同月多条记录互相覆盖
    # 季节数据（含 season 列，无 month 列）使用 (season, year) 去重（如 oni, roni）
    if "year" in sample and "month" in sample:
        if "day" in sample:
            col_defs.append('UNIQUE("year", "month", "day")')
        else:
            col_defs.append('UNIQUE("year", "month")')
    elif "year" in sample and "season" in sample:
        col_defs.append('UNIQUE("season", "year")')

    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _merge_mjo_rmm(conn: sqlite3.Connection) -> int:
    """合并 OMI(权威历史) + ROMI(近实时扩展) 为统一的 MJO RMM 序列，写入 ``mjo_rmm``。

    合并规则（OMI 优先，ROMI 仅补足缺口）：
      - 重叠日期（OMI 与 ROMI 都存在）：采用 OMI 权威发布值
      - ROMI 独有日期（OMI 已冻结于 2026-06-24，ROMI 持续更新）：采用 ROMI 值
    列与 ``omi_daily`` 对齐 (year, month, day, omi1, omi2, amplitude)，
    前端统一用 OMI→RMM 映射 (PC2→RMM1, -PC1→RMM2)。
    若 ``romi_daily`` 缺失则跳过；若 ``omi_daily`` 缺失（全新安装）则直接以 ROMI 全量作为结果。

    Returns:
        合并后的总行数。
    """
    present = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('omi_daily','romi_daily')"
        ).fetchall()
    }
    if "romi_daily" not in present:
        logger.warning("MJO merge: romi_daily missing, skip")
        return 0

    conn.execute('DROP TABLE IF EXISTS "mjo_rmm"')
    conn.execute(
        'CREATE TABLE "mjo_rmm" ('
        '"id" INTEGER PRIMARY KEY AUTOINCREMENT, '
        '"year" REAL, "month" REAL, "day" REAL, '
        '"omi1" REAL, "omi2" REAL, "amplitude" REAL, '
        'UNIQUE("year","month","day"))'
    )

    if "omi_daily" in present:
        # OMI 权威历史优先（覆盖所有重叠日期）
        conn.execute(
            'INSERT INTO "mjo_rmm" (year, month, day, omi1, omi2, amplitude) '
            'SELECT year, month, day, omi1, omi2, amplitude FROM "omi_daily"'
        )
        # ROMI 仅补充 OMI 中没有的日期（即 > OMI 最后日期的新数据，不污染历史）
        conn.execute(
            'INSERT INTO "mjo_rmm" (year, month, day, omi1, omi2, amplitude) '
            "SELECT r.year, r.month, r.day, r.romi1, r.romi2, r.amplitude "
            'FROM "romi_daily" r '
            "WHERE NOT EXISTS ("
            '  SELECT 1 FROM "omi_daily" o '
            "  WHERE o.year=r.year AND o.month=r.month AND o.day=r.day"
            ")"
        )
    else:
        conn.execute(
            'INSERT INTO "mjo_rmm" (year, month, day, omi1, omi2, amplitude) '
            'SELECT year, month, day, romi1, romi2, amplitude FROM "romi_daily"'
        )

    conn.commit()
    cnt = conn.execute('SELECT COUNT(*) FROM "mjo_rmm"').fetchone()[0]
    logger.info("MJO merge: built mjo_rmm with %d rows (OMI-priority + ROMI extension)", cnt)
    return cnt


def _table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    """返回表的所有列名。"""
    cur = conn.execute(f'PRAGMA table_info("{table}")')
    return [row[1] for row in cur.fetchall()]


def _unique_columns(conn: sqlite3.Connection, table: str) -> list[str] | None:
    """返回表某个 UNIQUE 约束的列名列表（优先 (year, month)）。

    用于 UPSERT 的冲突目标。若无显式唯一索引则返回 None。
    """
    cur = conn.execute(f'PRAGMA index_list("{table}")')
    candidates: list[list[str]] = []
    for row in cur.fetchall():
        idx_name = row[1]
        is_unique = row[2]
        if not is_unique:
            continue
        cur2 = conn.execute(f'PRAGMA index_info("{idx_name}")')
        cols = [r[2] for r in cur2.fetchall()]
        if cols:
            candidates.append(cols)
    # 优先选择 (year, month) 或 (season, year)
    for cols in candidates:
        if set(cols) == {"year", "month"}:
            return cols
    for cols in candidates:
        if set(cols) == {"season", "year"}:
            return cols
    return candidates[0] if candidates else None


def _insert_climate_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """插入或更新气候数据行 (UPSERT)。

    Bug 3 修复：将原 ``INSERT OR IGNORE`` 改为基于 ``ON CONFLICT`` 的 UPSERT，
    对同一 (year, month) 组合用最新值覆盖对应列，**未提供的列保持原值**。
    这等价于团队要求的 "INSERT OR IGNORE → 用最新值覆盖"，但避免了
    ``INSERT OR REPLACE`` 会清空其它列 (例如 qbo 表的 qbo_50) 的副作用，
    从而满足 "不要删除已有数据" 约束。

    另含数据质量守卫：仅当行包含完整冲突键且 month ∈ [1,12] 时才写入，
    避免长格式解析宽文件产生的半空/无效行污染数据。

    Args:
        conn: SQLite 连接。
        table: 目标表名。
        rows: 待写入的行字典列表。

    Returns:
        成功写入的行数。
    """
    table_cols = set(_table_columns(conn, table))
    conflict_cols = _unique_columns(conn, table)
    count = 0

    for row in rows:
        # 只保留表中实际存在的列
        filtered = {k: v for k, v in row.items() if k in table_cols}
        if not filtered:
            continue

        # 数据质量守卫：month 必须为合法月份 (1~12)
        if "month" in filtered and filtered["month"] is not None:
            try:
                m = float(filtered["month"])
            except (TypeError, ValueError):
                continue
            if m != int(m) or not (1 <= int(m) <= 12):
                continue
            filtered["month"] = int(m)
        if "year" in filtered and filtered["year"] is not None:
            try:
                filtered["year"] = int(float(filtered["year"]))
            except (TypeError, ValueError):
                continue

        # 冲突键列必须齐全，否则跳过 (避免插入半空行)
        if conflict_cols:
            if not all(c in filtered and filtered[c] is not None for c in conflict_cols):
                continue
            set_cols = [c for c in filtered if c not in conflict_cols]
            if not set_cols:
                continue  # 无可更新的数据列

            cols = list(filtered.keys())
            quoted = ", ".join(f'"{c}"' for c in cols)
            placeholders = ", ".join("?" for _ in cols)
            target = ", ".join(f'"{c}"' for c in conflict_cols)
            set_clause = ", ".join(f'"{c}" = excluded."{c}"' for c in set_cols)
            sql = (
                f'INSERT INTO "{table}" ({quoted}) VALUES ({placeholders}) '
                f"ON CONFLICT({target}) DO UPDATE SET {set_clause}"
            )
        else:
            # 无唯一约束：退化为 INSERT OR REPLACE
            cols = list(filtered.keys())
            quoted = ", ".join(f'"{c}"' for c in cols)
            placeholders = ", ".join("?" for _ in cols)
            sql = f'INSERT OR REPLACE INTO "{table}" ({quoted}) VALUES ({placeholders})'

        values = tuple(filtered[c] for c in cols)
        try:
            conn.execute(sql, values)
            count += 1
        except Exception as exc:
            logger.debug("Climate insert into %s failed: %s", table, exc)

    conn.commit()
    return count
