"""澳大利亚 MLA (Meat & Livestock Australia) Statistics API 数据获取适配器。

数据来源：MLA Statistics API。
API 方式：REST JSON，无需 API Key。
端点：13 个 report 端点 + saleyards + indicators。

迁移自 cattle_global/src/australia/mla/fetch_mla_api.py。
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from datetime import date
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "australia_mla"
BASE_URL = "https://api-mlastatistics.mla.com.au"
DELAY = 1.5  # 请求间隔（避免限流）
MAX_RETRIES = 3
START_YEAR = 2015

# 澳大利亚州列表
STATES = ["NSW", "SA", "VIC", "QLD", "WA", "TAS"]

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 13 个 report 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

REPORTS = [
    {"id": 1, "name": "report1_exports", "desc": "红肉出口", "shard_by": "year"},
    {"id": 2, "name": "report2_herd", "desc": "畜群存栏", "shard_by": "year_state"},
    {"id": 3, "name": "report3_slaughter_prod", "desc": "屠宰与产量", "shard_by": "year"},
    {"id": 4, "name": "report4_saleyard_arrivals", "desc": "交易市场到货", "shard_by": "year_category"},
    {"id": 5, "name": "report5_indicator_prices", "desc": "指标价格-按指标", "shard_by": "year_indicator"},
    {"id": 6, "name": "report6_prices_by_market", "desc": "指标价格-按市场", "shard_by": "skip"},
    {"id": 7, "name": "report7_global_prices", "desc": "全球牛价(AUS/USA)", "shard_by": "year_country"},
    {"id": 8, "name": "report8_us_domestic", "desc": "美国国内牛价", "shard_by": "year"},
    {"id": 9, "name": "report9_us_import", "desc": "美国进口肉价", "shard_by": "year"},
    {"id": 10, "name": "report10_nlrs_slaughter", "desc": "NLRS屠宰", "shard_by": "year_state_species"},
]


async def fetch_australia_mla(source_db_path: str) -> dict:
    """从 MLA Statistics API 拉取全部数据并写入源 DB。

    按年分片请求以避免超时，增量模式通过 fetch_state 表跳过已完成分片。

    Args:
        source_db_path: 源 DB 路径（cattle_mla.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    end_year = date.today().year
    total_inserted = 0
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

    # 确保业务表（避免首次 INSERT 时表不存在）
    _ensure_mla_tables(conn)

    timeout = aiohttp.ClientTimeout(total=120)

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for report in REPORTS:
                if report["shard_by"] == "skip":
                    logger.info("MLA report %d (%s): skip (too many shards)", report["id"], report["desc"])
                    continue

                logger.info("MLA report %d: %s", report["id"], report["desc"])

                for year in range(START_YEAR, end_year + 1):
                    shards = _get_shards(report["shard_by"], year)

                    for shard_key in shards:
                        chunk_key = f"{year}_{shard_key}"

                        # 检查增量
                        cur = conn.execute(
                            "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                            (SOURCE, str(report["id"]), chunk_key),
                        )
                        row = cur.fetchone()
                        if row and row[0]:
                            continue

                        params = _build_params(report["id"], year, shard_key)
                        url = f"{BASE_URL}/statistics/api/report/{report['id']}"

                        try:
                            async with session.get(url, params=params) as resp:
                                if resp.status != 200:
                                    logger.warning(
                                        "MLA r%d y%d %s: HTTP %d", report["id"], year, shard_key, resp.status
                                    )
                                    conn.execute(
                                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                                        (SOURCE, str(report["id"]), chunk_key),
                                    )
                                    conn.commit()
                                    continue

                                data: list[dict[str, Any]] = await resp.json()

                            if not data:
                                conn.execute(
                                    "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                                    (SOURCE, str(report["id"]), chunk_key),
                                )
                                conn.commit()
                                continue

                            count = _insert_report_data(conn, report["name"], data)
                            conn.execute(
                                "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                                (SOURCE, str(report["id"]), chunk_key, count),
                            )
                            conn.commit()
                            total_inserted += count
                            logger.debug("MLA r%d y%d %s: %d rows", report["id"], year, shard_key, count)

                        except Exception as exc:
                            logger.error("MLA r%d y%d %s: %s", report["id"], year, shard_key, exc)
                            total_errors += 1

                        await asyncio.sleep(DELAY)

    finally:
        conn.close()

    logger.info("MLA fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


def _get_shards(shard_type: str, year: int) -> list[str]:
    """根据分片类型返回分片键列表。"""
    if shard_type == "year":
        return [""]
    elif shard_type == "year_state":
        return STATES
    elif shard_type == "year_category":
        return ["Cattle", "Sheep", "Goats", "Pigs"]
    elif shard_type == "year_indicator":
        return [str(i) for i in range(1, 51)]  # indicator IDs 1-50
    elif shard_type == "year_country":
        return ["AUS", "USA"]
    elif shard_type == "year_state_species":
        return [f"{state}_{sp}" for state in STATES for sp in ["Cattle", "Sheep"]]
    return [""]


def _build_params(report_id: int, year: int, shard_key: str) -> dict:
    """根据 report 类型构建查询参数。"""
    params: dict[str, Any] = {"year": year}
    if shard_key in STATES:
        params["state"] = shard_key
    elif shard_key in ("Cattle", "Sheep", "Goats", "Pigs"):
        params["category"] = shard_key
    elif shard_key.isdigit():
        params["indicator_id"] = int(shard_key)
    elif shard_key in ("AUS", "USA"):
        params["country"] = shard_key
    elif "_" in shard_key:
        state, species = shard_key.split("_", 1)
        params["state"] = state
        params["species"] = species
    return params


def _insert_report_data(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """将 MLA API 返回的行写入 SQLite 表。"""
    if not rows:
        return 0

    # 自动建表（基于第一行结构）
    sample = rows[0]
    cols = list(sample.keys())
    _ensure_table_dynamic(conn, table, cols, sample)

    count = 0
    batch: list[tuple] = []
    for row in rows:
        values = tuple(row.get(c) for c in cols)
        batch.append(values)
        count += 1

        if len(batch) >= 1000:
            _batch_insert(conn, table, cols, batch)
            batch.clear()

    if batch:
        _batch_insert(conn, table, cols, batch)

    return count


def _ensure_mla_tables(conn: sqlite3.Connection) -> None:
    """确保 MLA 元数据表存在。"""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS reports_index (
            name TEXT, endpoint TEXT, source TEXT, parameters_json TEXT
        );
        CREATE TABLE IF NOT EXISTS saleyards (
            saleyard_id TEXT PRIMARY KEY, saleyard_desc TEXT,
            state_id TEXT, nrmr_desc TEXT
        );
        CREATE TABLE IF NOT EXISTS indicators (
            indicator_id INTEGER PRIMARY KEY, indicator_desc TEXT,
            species_id TEXT, indicator_units TEXT
        );
        -- v2.2: 拍卖市场价格明细
        CREATE TABLE IF NOT EXISTS mla_saleyard_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            saleyard_id TEXT,
            saleyard_name TEXT,
            category TEXT,
            species TEXT,
            indicator_desc TEXT,
            price_cents_per_kg REAL,
            price_dollars_per_head REAL,
            head_count INTEGER,
            avg_weight_kg REAL,
            inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(date, saleyard_id, category, indicator_desc)
        );
    """)


def _ensure_table_dynamic(conn: sqlite3.Connection, table_name: str, cols: list[str], sample: dict) -> None:
    """基于样本数据动态建表。"""
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for c in cols:
        val = sample.get(c)
        if isinstance(val, (int, float)):
            col_defs.append(f'"{c}" REAL')
        else:
            col_defs.append(f'"{c}" TEXT')

    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _batch_insert(conn: sqlite3.Connection, table: str, cols: list[str], rows: list[tuple]) -> None:
    quoted = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    conn.executemany(
        f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
        rows,
    )
