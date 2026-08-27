"""Eurostat Comext 牛肉贸易数据适配器。

数据来源：Eurostat API。
- 主数据源: DS-045409 (HS6 级别牛肉贸易) — 2025 年起已废弃 (HTTP 404)
- 降级数据源: ext_lt_intratrd (SITC 产品组级别食品贸易)

表结构: comext_beef_trade
- product: 产品代码 (HS6 或 SITC)
- flow: "1"=进口, "2"=出口
- time: 时间 (年度)
- value: 贸易额 (百万欧元)
- unit: "VALUE_IN_EUROS"
- reporter: 报告国 (EU 成员国)
- partner: 贸易伙伴 (EU27/Extra-EU/World)
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from typing import Any

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "europe_comext"
API_BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

# 原始 HS6 数据集 (已废弃)
DATASET_HS6 = "DS-045409"

# 降级数据集: SITC 产品组级别贸易
DATASET_FALLBACK = "ext_lt_intratrd"

# 牛肉相关 HS6 代码 (原始数据集使用)
CATTLE_HS6 = {
    "010210", "010221", "010229", "010231", "010239", "010290",
    "020110", "020120", "020130", "020210", "020220", "020230",
    "020610", "020621", "020622", "020629",
    "150210", "150290", "160250",
}

# 降级模式下的 SITC 食品类标签（_get_dim_label 返回 label 而非 code）
SITC_FOOD_LABEL = "Food, drinks and tobacco"

# 降级模式下关注的 indic_et 指标标签
INDIC_IMPORT_LABEL = "Imports in million of ECU/EURO"   # 进口额 (百万欧元)
INDIC_EXPORT_LABEL = "Exports in million of ECU/EURO"   # 出口额 (百万欧元)

# comext_beef_trade 表统一列结构
_TABLE_COLUMNS = ["product", "flow", "time", "value", "unit", "reporter", "partner"]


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
    """从 Eurostat 拉取牛肉/食品贸易数据并写入源 DB。

    优先尝试 HS6 级别数据集 (DS-045409)，若不可用则降级至
    SITC 产品组级别数据集 (ext_lt_intratrd) 的食品类贸易数据。

    Args:
        source_db_path: 源 DB 路径（cattle_europe.db）
        full_refresh: 是否全量刷新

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
            logger.info("Eurostat Comext: migrated fetch_state to add last_data_date column")
    except Exception:
        pass

    slice_key = "all"

    # 检查增量
    if not full_refresh:
        cur = conn.execute(
            "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
            (SOURCE, DATASET_HS6, slice_key),
        )
        row = cur.fetchone()
        if row and row[0]:
            logger.info("Eurostat Comext: already fetched, skipping")
            conn.close()
            return {"inserted": 0, "skipped": 0, "errors": 0}
    else:
        conn.execute(
            "DELETE FROM fetch_state WHERE source=? AND dataset=?",
            (SOURCE, DATASET_HS6),
        )
        conn.commit()

    # 确保数据表存在
    _ensure_comext_table(conn, source_db_path)

    # 部分数据集响应体大（ext_lt_intratrd ~61K cells），Eurostat 计算 + 跨国传输
    # 可能超过默认 600s。提升至 900s 提高成功率。
    timeout = aiohttp.ClientTimeout(total=900)

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            count = 0

            # ── 尝试 1: HS6 级别数据集 (DS-045409) ──
            try:
                logger.info("Eurostat Comext: trying %s (HS6)...", DATASET_HS6)
                async with session.get(
                    f"{API_BASE}/{DATASET_HS6}?format=JSON&lang=en&lastTimePeriod=24"
                ) as resp:
                    if resp.status == 200:
                        payload = await resp.json()
                        count = _parse_and_insert_hs6(conn, payload)
                        logger.info("Eurostat Comext HS6: %d rows", count)
                    else:
                        logger.warning(
                            "Eurostat Comext: %s returned HTTP %d, falling back to %s",
                            DATASET_HS6, resp.status, DATASET_FALLBACK,
                        )
            except asyncio.TimeoutError:
                logger.warning(
                    "Eurostat Comext HS6 (%s) timed out, falling back to %s",
                    DATASET_HS6, DATASET_FALLBACK,
                )
            except Exception as exc:
                logger.warning("Eurostat Comext HS6 failed: %s, falling back", exc)

            # ── 尝试 2: SITC 降级数据集 (ext_lt_intratrd) ──
            if count == 0:
                logger.info("Eurostat Comext: using fallback %s...", DATASET_FALLBACK)
                try:
                    async with session.get(
                        f"{API_BASE}/{DATASET_FALLBACK}?format=JSON&lang=en&lastTimePeriod=12"
                    ) as resp:
                        if resp.status == 200:
                            payload = await resp.json()
                            count = _parse_and_insert_fallback(conn, payload)
                            logger.info("Eurostat Comext fallback: %d rows", count)
                        else:
                            logger.error(
                                "Eurostat Comext fallback: HTTP %d", resp.status
                            )
                except asyncio.TimeoutError:
                    logger.error(
                        "Eurostat Comext fallback (%s) timed out — dataset too large",
                        DATASET_FALLBACK,
                    )
                except Exception as exc:
                    logger.error("Eurostat Comext fallback failed: %s", exc)

            # 仅当实际写入数据时才标记 completed=1
            if count > 0:
                conn.execute(
                    "INSERT OR REPLACE INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                    "VALUES(?,?,?,1,?,datetime('now'))",
                    (SOURCE, DATASET_HS6, slice_key, count),
                )
            else:
                logger.warning(
                    "Eurostat Comext: 0 rows fetched, NOT marking as completed"
                )
            conn.commit()

            try:
                _last = get_last_date(conn, "comext_beef_trade", "time")
                record_fetch_meta(conn, "eurostat_comext", last_date=_last, row_count=count)
            except Exception as _e:
                logger.warning(
                    "Swallowed exception (non-fatal, observability added): %s",
                    _e, exc_info=True,
                )

            return {"inserted": count, "skipped": 0, "errors": 0 if count > 0 else 1}

    except asyncio.TimeoutError:
        logger.error("Eurostat Comext: timed out after all attempts")
        return {"inserted": 0, "skipped": 0, "errors": 1}
    except Exception as exc:
        logger.error("Eurostat Comext: %s", exc)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    finally:
        conn.close()


def _ensure_comext_table(conn: sqlite3.Connection, source_db_path: str | None = None) -> None:
    """确保 comext_beef_trade 表存在（统一列结构）。schema 不匹配删除重建前先备份。"""
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='comext_beef_trade'"
    )
    if cursor.fetchone():
        # 检查列结构是否正确
        cur = conn.execute("PRAGMA table_info(comext_beef_trade)")
        existing_cols = {row[1] for row in cur.fetchall()}
        expected = set(_TABLE_COLUMNS)
        if expected.issubset(existing_cols):
            return
        # 列不匹配，删除重建
        logger.warning("comext_beef_trade schema mismatch, dropping and recreating")
        if source_db_path:
            backup_db(source_db_path, "comext_schema_drop")
        conn.execute("DROP TABLE IF EXISTS comext_beef_trade")

    col_defs = [f'"{c}" TEXT' for c in _TABLE_COLUMNS[:-1]] + [
        f'"{_TABLE_COLUMNS[-1]}" REAL'
    ]
    create_sql = f'CREATE TABLE IF NOT EXISTS comext_beef_trade ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _parse_and_insert_hs6(conn: sqlite3.Connection, payload: dict) -> int:
    """解析 HS6 级别 Comext 数据并插入。

    DS-045409 维度: freq, reporter, partner, product, flow, unit, time
    """
    order, cats, sizes = _parse_dims(payload)
    values = payload.get("value", {})
    logger.info("Eurostat Comext HS6 dims: %s, sizes: %s, values: %d", order, sizes, len(values))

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

        # 映射到统一列结构
        product = row_data.get("product", "")
        flow = row_data.get("flow", "")
        time_val = row_data.get("time", "")
        value = row_data.get("value")
        unit = row_data.get("unit", "")
        reporter = row_data.get("reporter", "")
        partner = row_data.get("partner", "")

        batch.append((product, flow, time_val, value, unit, reporter, partner))
        count += 1

        if len(batch) >= 5000:
            _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)
            batch.clear()
            logger.debug("Eurostat Comext HS6: %d rows...", count)

    if batch:
        _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)

    return count


def _parse_and_insert_fallback(conn: sqlite3.Connection, payload: dict) -> int:
    """解析 SITC 降级数据 (ext_lt_intratrd) 并插入。

    维度: freq, indic_et, sitc06, partner, geo, time
    仅提取 SITC0_1 (Food, drinks and tobacco) 的进口/出口额。
    """
    order, cats, sizes = _parse_dims(payload)
    values = payload.get("value", {})
    logger.info("Eurostat Comext fallback dims: %s, values: %d", order, len(values))

    # 构建 indic_et → flow 映射
    indic_cats = cats.get("indic_et", {})
    sitc_cats = cats.get("sitc06", {})

    count = 0
    batch: list[tuple] = []

    for idx_str, val in values.items():
        flat_idx = int(idx_str)
        idx_dict = _decode_flat(flat_idx, order, sizes)

        # 提取各维度
        indic = _get_dim_label(idx_dict, cats, "indic_et", order)
        sitc = _get_dim_label(idx_dict, cats, "sitc06", order)
        partner = _get_dim_label(idx_dict, cats, "partner", order)
        geo = _get_dim_label(idx_dict, cats, "geo", order)
        time_val = _get_dim_label(idx_dict, cats, "time", order)

        # 仅关注食品类 (SITC0_1: Food, drinks and tobacco)
        if sitc != SITC_FOOD_LABEL:
            continue

        # 映射 indic_et → flow
        if indic == INDIC_IMPORT_LABEL:
            flow = "1"  # 进口
        elif indic == INDIC_EXPORT_LABEL:
            flow = "2"  # 出口
        else:
            continue  # 跳过其他指标 (贸易余额、份额等)

        value = _sfloat(val)

        batch.append((sitc, flow, time_val, value, "VALUE_IN_EUROS", geo, partner))
        count += 1

        if len(batch) >= 5000:
            _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)
            batch.clear()
            logger.debug("Eurostat Comext fallback: %d rows...", count)

    if batch:
        _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)

    return count


def _get_dim_label(
    idx_dict: dict[str, int],
    cats: dict[str, dict[str, str]],
    dim_id: str,
    order: list[str],
) -> str:
    """从维度索引获取标签。"""
    if dim_id not in cats:
        return ""
    idx = str(idx_dict.get(dim_id, 0))
    return cats[dim_id].get(idx, idx)


def _batch_insert(conn: sqlite3.Connection, table: str, cols: list[str], rows: list[tuple]) -> None:
    """批量插入并立即提交。

    大响应解析可能耗时数十秒，若进程在解析中途崩溃，
    不提交会导致已解析的数据全部丢失。每批提交确保增量持久化。
    """
    quoted = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    conn.executemany(
        f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
        rows,
    )
    conn.commit()
