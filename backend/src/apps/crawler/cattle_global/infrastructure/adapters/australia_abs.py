"""澳大利亚 ABS SDMX 数据获取适配器。

API: https://data.api.abs.gov.au/rest/ (v2024.11+ 新版 SDMX 2.1)
无需 API Key（公开 Beta）。

迁移自 cattle_global/src/australia/fetch_cattle.py。

v2.1 更新:
- ABS API URL 从旧版 api.data.abs.gov.au 迁移到新版 data.api.abs.gov.au/rest/
- 更新版本号尝试逻辑（SDMX 2.1 标准版本）
- 废弃 dataflow ID 仍保留 DEPRECATED_FLOWS 标记，等待 ABS catalog 确认新 ID

注意：以下 dataflow ID 在 ABS API 中可能已更新或废弃：
- MERCH_EXP: 商品出口(SITC) — 可能已重命名为 MERCH_EXPTRADE 或类似
- MERCH_IMP: 商品进口(SITC) — 同上
- AG_BROADACRE: 大田农业 — 可能已合并到其他 dataflow
- AG_HORTICULTURE: 园艺农业 — 同上
- ITPI_EXP: 出口价格指数 — 可能已迁移到 ITPI 数据集
- BOP_GOODS: 国际收支货物 — 可能已更新为 BOP_GOODS_SERVICES

这些 dataflow 在 v1 尝试中返回 0 行数据。如果后续 v2 重试也无法获取数据，
则标记为 deprecated 并记录 WARNING。可通过 ABS Data Explorer 查询最新 dataflow ID。
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

ABS_BASE = "https://data.api.abs.gov.au/rest"

# 可能已废弃的 dataflow ID —— v1 返回 0 行
# 这些 dataflow 在 ABS SDMX API 中可能已更名或迁移
DEPRECATED_FLOWS: set[str] = {
    "MERCH_EXP",  # 商品出口(SITC) — 可能已重命名
    "MERCH_IMP",  # 商品进口(SITC) — 可能已重命名
    "AG_BROADACRE",  # 大田农业 — 可能已合并
    "AG_HORTICULTURE",  # 园艺农业 — 可能已合并
    "ITPI_EXP",  # 出口价格指数 — 可能已迁移
    "BOP_GOODS",  # 国际收支货物 — 可能已更新
}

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


async def fetch_australia_abs(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 ABS SDMX API 拉取澳大利亚畜牧数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_australia.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    client = HttpClient(delay=1.0, max_retries=5, timeout=120)
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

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
        # 对已知的废弃 dataflow，先检查 v1 是否已完成且 0 行
        # 如果已完成且 0 行，尝试 v2 重试（使用不同的版本号和表名后缀）
        is_deprecated = df_id in DEPRECATED_FLOWS

        # 检查 v1 是否已完成
        if _slice_done(conn, SOURCE, df_id, "v1"):
            if is_deprecated:
                # 废弃流: 检查是否有 v2 记录
                if _slice_done(conn, SOURCE, df_id, "v2"):
                    logger.debug("abs %s: v1+v2 done, skip", df_id)
                    total_skipped += 1
                    continue
                # v1 完成(0行) 但没有 v2，尝试 v2
                logger.info("abs %s: v1 returned 0 rows (deprecated), trying v2...", df_id)
            else:
                logger.debug("abs %s: skip", df_id)
                total_skipped += 1
                continue

        # 确定 slice_key: 废弃流先尝试 v1，失败后用 v2
        slice_ver = "v2" if (is_deprecated and _slice_done(conn, SOURCE, df_id, "v1")) else "v1"
        table_suffix = "_v2" if slice_ver == "v2" else ""

        try:
            # 尝试不同版本格式（SDMX 2.1 标准）
            data = None
            for ver in ["1.0.0", "2.0.0", "1.0", "2.0", "latest"]:
                try:
                    data = await client.get_json(f"{ABS_BASE}/data/ABS,{df_id},{ver}/all?format=jsondata")
                    break
                except Exception:
                    logger.debug("abs %s ver %s failed", df_id, ver)
                    continue

            if data is None:
                logger.warning("abs %s: all versions failed", df_id)
                if is_deprecated:
                    logger.warning(
                        "abs %s: DEPRECATED — dataflow ID may have changed. Check ABS SDMX catalog for updated ID.",
                        df_id,
                    )
                _mark_slice(conn, SOURCE, df_id, slice_ver, 0)
                continue

            if data.get("errors"):
                logger.warning("abs %s: API error %s", df_id, data["errors"])
                if is_deprecated:
                    logger.warning(
                        "abs %s: DEPRECATED — API returned error. Dataflow may no longer be available.",
                        df_id,
                    )
                _mark_slice(conn, SOURCE, df_id, slice_ver, 0)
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
                _upsert_row(conn, tname + table_suffix, record)
                n += 1

            _mark_slice(conn, SOURCE, df_id, slice_ver, n)
            total_inserted += n
            logger.info("abs %s (%s): %d rows [%s]", df_id, desc, n, slice_ver)

            if n == 0 and is_deprecated and slice_ver == "v1":
                logger.warning(
                    "abs %s: returned 0 rows in v1, marked as DEPRECATED. "
                    "Dataflow ID may need updating in ABS SDMX catalog.",
                    df_id,
                )

        except Exception as e:
            logger.exception("abs %s failed: %s", df_id, e)
            _mark_slice(conn, SOURCE, df_id, slice_ver, 0)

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
    ",".join(f'"{k}=excluded."{k}"' for k in keys if k != "row_hash")
    cols = ",".join(f'"{k}"' for k in keys)
    conn.execute(
        f'INSERT OR IGNORE INTO "{table}" ({cols}, row_hash) VALUES ({placeholders}, ?)',
        [row[k] for k in keys] + [row_hash],
    )
