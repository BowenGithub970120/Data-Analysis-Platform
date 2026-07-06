"""澳大利亚 ABS SDMX 数据获取适配器。

API: https://api.data.abs.gov.au
无需 API Key。

迁移自 cattle_global/src/australia/fetch_cattle.py。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient

logger = logging.getLogger(__name__)

ABS_BASE = "https://api.data.abs.gov.au"

# 关键数据流
CATTLE_FLOWS = [
    ("LSTOCK_SLAUGHT", "aus_slaughter", "牲畜屠宰"),
    ("LSTOCK_MEAT", "aus_meat_prod", "肉类产量"),
    ("MERCH_EXP", "aus_merch_export", "商品出口(SITC)"),
    ("MERCH_IMP", "aus_merch_import", "商品进口(SITC)"),
    ("AG_BROADACRE", "aus_broadacre", "大田农业"),
    ("AG_HORTICULTURE", "aus_horticulture", "园艺农业"),
    ("ITPI_EXP", "aus_export_price_idx", "出口价格指数"),
    ("BOP_GOODS", "aus_bop_goods", "国际收支货物"),
]


def _sfloat(val) -> float | None:
    try:
        import math
        v = float(val)
        return None if math.isnan(v) else v
    except (ValueError, TypeError):
        return None


async def fetch_australia_abs(source_db_path: str) -> dict:
    """从 ABS SDMX API 拉取澳大利亚畜牧数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_australia.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import sqlite3

    client = HttpClient(delay=1.0, max_retries=5, timeout=120)
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    SOURCE = "australia_abs"
    total_inserted = 0
    total_skipped = 0

    for df_id, tname, desc in CATTLE_FLOWS:
        if _slice_done(conn, SOURCE, df_id, "v1"):
            logger.debug("abs %s: skip", df_id)
            total_skipped += 1
            continue

        try:
            # 尝试不同版本格式
            data = None
            for ver in ["1.0.0", "1.0"]:
                try:
                    data = await client.get_json(f"{ABS_BASE}/data/ABS,{df_id},{ver}/all?format=jsondata")
                    break
                except Exception:
                    logger.debug("abs %s ver %s failed", df_id, ver)
                    continue

            if data is None:
                logger.warning("abs %s: all versions failed", df_id)
                _mark_slice(conn, SOURCE, df_id, "v1", 0)
                continue

            if data.get("errors"):
                logger.warning("abs %s: API error %s", df_id, data["errors"])
                _mark_slice(conn, SOURCE, df_id, "v1", 0)
                continue

            data_section = data["data"]
            struct = data_section["structures"][0]
            obs_dims = struct["dimensions"]["observation"]
            dim_order = [d["id"] for d in obs_dims]
            col_order = [d.lower().replace("-", "_")[:30] for d in dim_order]

            # 解析维度元数据
            dim_meta = {}
            for d in obs_dims:
                did = d["id"]
                vals = [v.get("name", str(v["id"])) for v in d.get("values", [])]
                dim_meta[did] = vals

            ds = data_section["dataSets"][0]
            observations = ds.get("observations", {})

            n = 0
            for key, val in observations.items():
                if not isinstance(val, list) or len(val) < 1:
                    continue
                indices = key.split(":")
                if len(indices) != len(dim_order):
                    continue
                record = {}
                for i, did in enumerate(dim_order):
                    idx = int(indices[i])
                    label = dim_meta[did][idx] if idx < len(dim_meta[did]) else str(indices[i])
                    record[col_order[i]] = label
                v = _sfloat(val[0])
                record["value"] = v if v is not None else 0
                _upsert_row(conn, tname, record)
                n += 1

            _mark_slice(conn, SOURCE, df_id, "v1", n)
            total_inserted += n
            logger.info("abs %s (%s): %d rows", df_id, desc, n)

        except Exception as e:
            logger.exception("abs %s failed: %s", df_id, e)
            _mark_slice(conn, SOURCE, df_id, "v1", 0)

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": 0}


def _slice_done(conn, source: str, dataset: str, slice_key: str) -> bool:
    cur = conn.execute(
        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (source, dataset, slice_key),
    ).fetchone()
    return bool(cur and cur[0])


def _mark_slice(conn, source: str, dataset: str, slice_key: str, row_count: int) -> None:
    conn.execute(
        "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
        "VALUES(?,?,?,1,?,datetime('now')) "
        "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
        "completed=1, row_count=?, updated_at=datetime('now')",
        (source, dataset, slice_key, row_count, row_count),
    )
    conn.commit()


def _upsert_row(conn, table: str, row: dict) -> None:
    import hashlib
    row_hash = hashlib.md5(
        "|".join("" if row.get(c) is None else str(row[c]) for c in sorted(row.keys())).encode("utf-8")
    ).hexdigest()
    keys = list(row.keys())
    placeholders = ",".join("?" * len(keys))
    update_set = ",".join(f'"{k}=excluded."{k}"' for k in keys if k != "row_hash")
    cols = ",".join(f'"{k}"' for k in keys)
    conn.execute(
        f'INSERT OR IGNORE INTO "{table}" ({cols}, row_hash) VALUES ({placeholders}, ?)',
        [row[k] for k in keys] + [row_hash],
    )
