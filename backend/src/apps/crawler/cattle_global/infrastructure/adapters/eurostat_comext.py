"""Eurostat Comext 牛肉贸易数据适配器 (DS-045409)。

数据来源：Eurostat Comext (欧盟对外贸易统计)。
API 方式：Eurostat JSON v2 flat-index API。
数据集：DS-045409 — EU + 成员国牛肉贸易 (HS6 级别)。

迁移自 cattle_global/src/europe/fetch_comext.py。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "europe_comext"
API_BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
DATASET = "DS-045409"

# 牛肉相关 HS6 代码
CATTLE_HS6 = {
    "010210",
    "010221",
    "010229",
    "010231",
    "010239",
    "010290",
    "020110",
    "020120",
    "020130",
    "020210",
    "020220",
    "020230",
    "020610",
    "020621",
    "020622",
    "020629",
    "150210",
    "150290",
    "160250",
}


def _parse_dims(payload: dict) -> tuple[list[str], dict[str, dict[str, str]], dict[str, int]]:
    """解析 Eurostat flat-index 维度结构。

    Returns:
        (order, cats, sizes) — 维度顺序、每维度索引→标签映射、每维度大小
    """
    dims = payload.get("dimension", {})
    order = list(dims.keys())
    cats: dict[str, dict[str, str]] = {}
    sizes: dict[str, int] = {}
    for dim_id in order:
        dm = dims[dim_id]
        cat = dm.get("category", {})
        idx_map = cat.get("index", {})
        lbl_map = cat.get("label", {})
        cats[dim_id] = {str(v): lbl_map.get(k, k) for k, v in idx_map.items()}
        sizes[dim_id] = len(idx_map)
    return order, cats, sizes


def _decode_flat(flat_idx: int, order: list[str], sizes: dict[str, int]) -> dict[str, int]:
    """将 flat index 解码为各维度索引。"""
    result: dict[str, int] = {}
    divisor = 1
    for dim_id in reversed(order):
        sz = sizes[dim_id]
        result[dim_id] = (flat_idx // divisor) % sz
        divisor *= sz
    return result


def _sfloat(val: Any) -> float | None:
    """安全浮点数转换。"""
    try:
        import math

        v = float(val)
        return None if math.isnan(v) else v
    except (ValueError, TypeError):
        return None


async def fetch_eurostat_comext(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Eurostat Comext 拉取牛肉贸易数据并写入源 DB。

    DS-045409 结构：
    - 维度：freq, reporter, partner, product, flow, unit, time
    - 报告国：EU27_2020 + 27 个成员国
    - 产品：HS6 牛肉代码
    - 流向：进口(1) / 出口(2)
    - 单位：VALUE_IN_EUROS, QUANTITY_IN_KG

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
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)

    # 检查增量（full_refresh 时跳过）
    if not full_refresh:
        cur = conn.execute(
            "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
            (SOURCE, DATASET, "all"),
        )
        row = cur.fetchone()
        if row and row[0]:
            logger.info("Eurostat Comext %s: already fetched, skipping", DATASET)
            conn.close()
            return {"inserted": 0, "skipped": 0, "errors": 0}

    logger.info("Eurostat Comext: fetching %s structure...", DATASET)
    timeout = aiohttp.ClientTimeout(total=600)

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            # 获取结构
            async with session.get(f"{API_BASE}/{DATASET}?format=JSON&lang=en") as resp:
                struct = await resp.json()

            order, cats, sizes = _parse_dims(struct)
            logger.info("Eurostat Comext dims: %s, sizes: %s", order, sizes)

            # 获取完整数据
            logger.info("Eurostat Comext: fetching full data...")
            async with session.get(f"{API_BASE}/{DATASET}?format=JSON&lang=en") as resp:
                payload = await resp.json()

            values = payload.get("value", {})
            logger.info("Eurostat Comext: %d values", len(values))

            # 准备维度列
            dim_cols = [d.lower().replace("-", "_")[:30] for d in order]
            col_order = dim_cols + ["value"]

            tname = "comext_beef_trade"
            _ensure_table(conn, tname, col_order)

            count = 0
            batch: list[tuple] = []
            for idx_str, val in values.items():
                flat_idx = int(idx_str)
                idx_dict = _decode_flat(flat_idx, order, sizes)

                # 构建行数据
                row_data: dict[str, Any] = {}
                for dim_id in order:
                    col = dim_id.lower().replace("-", "_")[:30]
                    cat_idx = str(idx_dict.get(dim_id, 0))
                    label = cats.get(dim_id, {}).get(cat_idx, cat_idx)
                    row_data[col] = label

                row_data["value"] = _sfloat(val)
                batch.append(tuple(row_data.get(c) for c in col_order))
                count += 1

                if len(batch) >= 5000:
                    _batch_insert(conn, tname, col_order, batch)
                    batch.clear()
                    logger.debug("Eurostat Comext: %d rows...", count)

            if batch:
                _batch_insert(conn, tname, col_order, batch)

            conn.execute(
                "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                (SOURCE, DATASET, "all", count),
            )
            conn.commit()
            logger.info("Eurostat Comext: done, %d rows", count)

            return {"inserted": count, "skipped": 0, "errors": 0}

    except Exception as exc:
        logger.error("Eurostat Comext: %s", exc)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    finally:
        conn.close()


def _ensure_table(conn: sqlite3.Connection, table_name: str, columns: list[str]) -> None:
    """确保表存在。"""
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
    """批量插入。"""
    quoted = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    conn.executemany(
        f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
        rows,
    )
