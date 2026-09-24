"""Eurostat 牛群/猪群存栏数据适配器。

数据来源：Eurostat。
API 方式：Eurostat JSON v2 API。
数据集：
- apro_mt_lscatl: 活牛屠宰 (按年龄/性别分类)
- apro_mt_lspig: 猪存栏量

迁移自 cattle_global/src/eurostat/fetch_herds.py。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "europe_herds"
API_BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

DATASETS = {
    "apro_mt_lscatl": {
        "name": "euro_cattle_herds_v2",  # v2 对齐前端 extractors + data-cleaner 引用
        "desc": "牛存栏量",
        "dim_cols": ["freq", "unit", "animals", "month", "geo"],
    },
    "apro_mt_lspig": {
        "name": "euro_pig_herds",
        "desc": "猪存栏量",
        "dim_cols": ["freq", "unit", "animals", "month", "geo"],
    },
}


async def fetch_eurostat_herds(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Eurostat 拉取牛群/猪群存栏数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_europe.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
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
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("Eurostat herds: migrated fetch_state to add last_data_date column")
    except Exception:
        pass

    total_inserted = 0
    total_errors = 0
    timeout = aiohttp.ClientTimeout(total=600)

    try:
        async with guarded_session(timeout=timeout) as session:
            for code, info in DATASETS.items():
                tname = info["name"]

                # 检查增量（full_refresh 时跳过）
                if not full_refresh:
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, code, "all"),
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        logger.debug("Eurostat herds %s: already fetched, skip", code)
                        continue

                logger.info("Eurostat herds: fetching %s (%s)", code, info["desc"])
                url = f"{API_BASE}/{code}"

                try:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            logger.warning("Eurostat herds %s: HTTP %d", code, resp.status)
                            total_errors += 1
                            continue

                        data: dict[str, Any] = await resp.json()

                    dims = data.get("dimension", {})
                    values = data.get("value", {})
                    logger.info("Eurostat herds %s: %d dims, %d values", code, len(dims), len(values))

                    # 构建列标签查找
                    cat_labels: dict[str, dict[str, str]] = {}
                    for dim, meta in dims.items():
                        cat_labels[dim] = {}
                        for k, v in meta.get("category", {}).get("label", {}).items():
                            cat_labels[dim][str(k)] = v

                    # 确保表存在
                    col_order = info["dim_cols"] + ["value"]
                    _ensure_table(conn, tname, col_order)

                    count = 0
                    batch: list[tuple] = []
                    for idx_str, val in values.items():
                        parts = idx_str.split(":")
                        row_data: dict[str, Any] = {}
                        for i, dim in enumerate(info["dim_cols"]):
                            if i < len(parts) and dim in cat_labels:
                                row_data[dim] = cat_labels[dim].get(parts[i], parts[i])
                            elif i < len(parts):
                                row_data[dim] = parts[i]
                            else:
                                row_data[dim] = None
                        row_data["value"] = val
                        batch.append(tuple(row_data.get(c) for c in col_order))
                        count += 1

                        if len(batch) >= 5000:
                            _batch_insert(conn, tname, col_order, batch)
                            batch.clear()

                    if batch:
                        _batch_insert(conn, tname, col_order, batch)

                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state "
                        "(source, dataset, slice_key, completed, row_count, updated_at) "
                        "VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, code, "all", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("Eurostat herds %s: done, %d rows", tname, count)

                except Exception as exc:
                    logger.error("Eurostat herds %s: %s", code, exc)
                    total_errors += 1

    finally:
        try:
            _last = get_last_date(conn, "euro_cattle_herds_v2", "month")
            record_fetch_meta(conn, "eurostat_herds", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )
        conn.close()

    logger.info(
        "Eurostat herds fetch complete: inserted=%d, errors=%d",
        total_inserted,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


def _ensure_table(conn: sqlite3.Connection, table_name: str, columns: list[str]) -> None:
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = [f'"{c}" TEXT' for c in columns[:-1]] + [f'"{columns[-1]}" REAL']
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
