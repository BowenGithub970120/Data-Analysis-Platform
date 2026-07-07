"""UN Comtrade 数据获取适配器。

API: https://comtradeapi.un.org/public/v1/preview/C/A/HS
无需 API Key（preview 端点）。

迁移自 cattle_global/src/comtrade/fetch_trade.py。
"""

from __future__ import annotations

import asyncio
import logging

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient

logger = logging.getLogger(__name__)

COMT_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

HS_CODES = {
    "0102": "活牛",
    "0201": "鲜冷牛肉",
    "0202": "冻牛肉",
    "0206": "牛杂碎",
    "4101": "生牛皮",
    "160250": "加工牛肉",
    "0401": "鲜奶&奶油",
    "0402": "浓缩乳",
    "0405": "黄油",
    "0406": "奶酪",
    "051110": "牛精液",
}

TARGETS = [(76, "巴西"), (97, "EU27")]


async def fetch_comtrade(source_db_path: str) -> dict:
    """从 UN Comtrade API 拉取巴西+EU27 贸易数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_comtrade.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import sqlite3

    client = HttpClient(delay=1.5, max_retries=5, timeout=60)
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

    SOURCE = "comtrade"
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    for code, name in TARGETS:
        for year in range(2000, 2026):
            for hs_code, hs_name in HS_CODES.items():
                for flow in ("X", "M"):
                    sid = f"{code}_{hs_code}_{flow}_{year}"

                    if _slice_done(conn, SOURCE, sid, "v1"):
                        total_skipped += 1
                        continue

                    try:
                        data = await client.get_json(
                            COMT_URL,
                            params={
                                "reporterCode": code,
                                "period": str(year),
                                "cmdCode": hs_code,
                                "flowCode": flow,
                                "partnerCode": 0,
                            },
                        )

                        items = data.get("data", [])
                        for item in items:
                            _upsert_row(
                                conn,
                                "comtrade_trade",
                                {
                                    "reporter_code": code,
                                    "reporter_name": name,
                                    "year": year,
                                    "hs_code": hs_code,
                                    "hs_name": hs_name,
                                    "flow": flow,
                                    "qty_kg": item.get("netWgt") or 0,
                                    "value_usd": item.get("primaryValue") or 0,
                                },
                            )
                            total_inserted += 1

                        _mark_slice(conn, SOURCE, sid, "v1", len(items))
                        logger.debug("comtrade %s %d %s(%s): %d", name, year, hs_code, flow, len(items))

                        await asyncio.sleep(1.5)

                    except Exception as e:
                        logger.warning("comtrade %s %d %s(%s) failed: %s", name, year, hs_code, flow, e)
                        total_errors += 1
                        await asyncio.sleep(3)

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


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
