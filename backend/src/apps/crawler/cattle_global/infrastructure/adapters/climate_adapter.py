"""全球气候/海洋指数数据获取适配器。

数据来源：NOAA PSL (Physical Sciences Laboratory), NCEP 等。
下载方式：HTTP 下载 .txt/.dat/.csv 文件 → 解析 → 写入源 DB。

指数覆盖（共 29 表, 60+ 时间序列）：
  ENSO 系列: nino_sst, nino_weekly, oni, soi, mei, best, tni, espi, eof_pac, pac_warmpool
  太平洋年代际: pdo, np, ipo, noi
  大西洋: amo, nao, tna_tsa, amm, car, whwp, nta_sst, atl_tripole
  极地/平流层: ao_aao, qbo
  印度洋/非洲: iod, sahel
  遥相关: teleconn(PNA,WP,EP/NP), ea_wr
  MJO: mjo_vp200
  区域降水: ne_brazil_rain, sw_monsoon
  辐射: olr
  大西洋热带 SST: atl_sst

迁移自 cattle_global/src/climate/fetch_climate.py (1,456 行)。
"""

from __future__ import annotations

import logging
import re
import sqlite3
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "climate"
TIMEOUT = 30

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 指数定义：名称 → (URL, 解析器类型, 表名)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CLIMATE_INDICES: list[dict[str, Any]] = [
    # ── ENSO 系列 ──
    {
        "key": "nino_sst",
        "table": "nino_sst",
        "desc": "Niño 1+2/3/3.4/4 SST 月频",
        "url": "https://psl.noaa.gov/data/correlation/nina1.data",
        "parser": "columnar_txt",
    },
    {
        "key": "nino_weekly",
        "table": "nino_weekly",
        "desc": "Niño 1+2/3/3.4/4 SST 周频",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/wksst8110.for",
        "parser": "fixed_width",
    },
    {
        "key": "oni",
        "table": "oni",
        "desc": "Oceanic Niño Index 季度",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt",
        "parser": "columnar_txt",
    },
    {
        "key": "soi",
        "table": "soi",
        "desc": "Southern Oscillation Index 月频",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/soi",
        "parser": "columnar_txt",
    },
    {
        "key": "mei",
        "table": "mei",
        "desc": "Multivariate ENSO Index v2",
        "url": "https://psl.noaa.gov/enso/mei/data/meiv2.data",
        "parser": "columnar_txt",
    },
    {
        "key": "best",
        "table": "best",
        "desc": "Bivariate ENSO Timeseries",
        "url": "https://www.cpc.ncep.noaa.gov/data/indices/best",
        "parser": "columnar_txt",
    },
    {
        "key": "tni",
        "table": "tni",
        "desc": "Trans-Niño Index",
        "url": "https://psl.noaa.gov/data/correlation/tni.data",
        "parser": "columnar_txt",
    },
    {
        "key": "espi",
        "table": "espi",
        "desc": "ENSO Precipitation Index",
        "url": "https://psl.noaa.gov/data/correlation/espi.data",
        "parser": "columnar_txt",
    },
    {
        "key": "eof_pac",
        "table": "eof_pac",
        "desc": "Tropical Pacific SST 1st EOF",
        "url": "https://psl.noaa.gov/data/correlation/eofpac.data",
        "parser": "columnar_txt",
    },
    {
        "key": "pac_warmpool",
        "table": "pac_warmpool",
        "desc": "Pacific Warmpool SST",
        "url": "https://psl.noaa.gov/data/correlation/wpac.data",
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
    {
        "key": "np",
        "table": "np",
        "desc": "North Pacific Pattern",
        "url": "https://psl.noaa.gov/data/correlation/np.data",
        "parser": "columnar_txt",
    },
    {
        "key": "noi",
        "table": "noi",
        "desc": "Northern Oscillation Index",
        "url": "https://psl.noaa.gov/data/correlation/noi.data",
        "parser": "columnar_txt",
    },
    # ── 大西洋 ──
    {
        "key": "amo",
        "table": "amo",
        "desc": "Atlantic Multidecadal Oscillation",
        "url": "https://psl.noaa.gov/data/correlation/amon.us.long.data",
        "parser": "columnar_txt",
    },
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
        "desc": "Tropical North/South Atlantic",
        "url": "https://psl.noaa.gov/data/correlation/tna.data",
        "parser": "columnar_txt",
    },
    {
        "key": "amm",
        "table": "amm",
        "desc": "Atlantic Meridional Mode",
        "url": "https://psl.noaa.gov/data/correlation/amm.data",
        "parser": "columnar_txt",
    },
    {
        "key": "car",
        "table": "car",
        "desc": "Caribbean SST Index",
        "url": "https://psl.noaa.gov/data/correlation/car.data",
        "parser": "columnar_txt",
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
    },
    {
        "key": "qbo",
        "table": "qbo",
        "desc": "Quasi-Biennial Oscillation",
        "url": "https://psl.noaa.gov/data/correlation/qbo.data",
        "parser": "columnar_txt",
    },
    # ── 印度洋/非洲 ──
    {
        "key": "iod",
        "table": "iod",
        "desc": "Indian Ocean Dipole",
        "url": "https://psl.noaa.gov/data/correlation/dmi.data",
        "parser": "columnar_txt",
    },
    # ── 遥相关 ──
    {
        "key": "teleconn",
        "table": "teleconn",
        "desc": "PNA, WP, EP/NP Teleconnections",
        "url": "https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.pna.monthly.b5001.current.ascii.table",
        "parser": "columnar_txt",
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
    },
]

# 跳过类型（HTML 页面或超大数据集，需要特殊处理）
SKIP_PARSERS = {"skip_html", "skip_large"}


async def fetch_climate(source_db_path: str) -> dict:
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

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)

    timeout = aiohttp.ClientTimeout(total=TIMEOUT)

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for idx in CLIMATE_INDICES:
                key = idx["key"]
                table_name = idx["table"]

                if idx["parser"] in SKIP_PARSERS:
                    logger.debug("Climate %s: skip (parser=%s)", key, idx["parser"])
                    total_skipped += 1
                    continue

                # 检查增量
                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                    (SOURCE, key, "latest"),
                )
                row = cur.fetchone()
                if row and row[0]:
                    logger.debug("Climate %s: already fetched, skip", key)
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

                    # 解析文本数据
                    rows = _parse_columnar_txt(text, key)

                    if not rows:
                        logger.warning("Climate %s: no data parsed", key)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                            (SOURCE, key, "latest"),
                        )
                        conn.commit()
                        continue

                    # 确保表存在
                    _ensure_climate_table(conn, table_name, rows[0])

                    # 写入数据
                    count = _insert_climate_rows(conn, table_name, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, key, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("Climate %s: done, %d rows", key, count)

                except Exception as exc:
                    logger.error("Climate %s: %s", key, exc)
                    total_errors += 1

    finally:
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


def _parse_columnar_txt(text: str, source_key: str) -> list[dict[str, Any]]:
    """解析 NOAA 列式文本数据（空格/制表符分隔）。

    典型格式：
        YR   MON   NINO1+2   NINO3   NINO3.4   NINO4
        1950   1     23.5     24.2     25.1      27.3
    """
    lines = text.strip().split("\n")
    rows = []

    # 找到表头行（包含年份列的行）
    header_idx = -1
    for i, line in enumerate(lines):
        if re.search(r"(YR|YEAR|year)\s", line):
            header_idx = i
            break

    if header_idx < 0:
        # 无表头，尝试直接解析（假设第1列为年份）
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
        "ANOM": "anomaly",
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
        "NATL": "natl",
        "SATL": "satl",
        "TROP": "trop",
    }
    cols = []
    for p in parts:
        p_clean = p.strip().upper()
        cols.append(aliases.get(p_clean, p_clean.lower().replace(".", "_").replace("+", "_")))
    return cols


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _ensure_climate_table(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    """确保气候指数表存在。"""
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        if isinstance(val, (int, float)):
            col_defs.append(f'"{key}" REAL')
        else:
            col_defs.append(f'"{key}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_climate_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """插入气候数据行。"""
    import hashlib

    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = list(row.keys())
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception:
            pass

    conn.commit()
    return count
