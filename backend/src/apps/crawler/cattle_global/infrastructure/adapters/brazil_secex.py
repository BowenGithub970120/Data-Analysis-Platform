"""巴西 SECEX Comex Stat 数据获取适配器。

API: https://api-comexstat.mdic.gov.br
无需 API Key。

迁移自 cattle_global/src/brazil/api.py + fetch_trade.py。
"""

from __future__ import annotations

import logging
from datetime import datetime

import pandas as pd

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient

logger = logging.getLogger(__name__)

# SECEX API 基地址
BASE_URL = "https://api-comexstat.mdic.gov.br"

SOURCE = "brazil_secex"

# 牛肉相关 NCM 8 位编码
CATTLE_NCM8 = [
    "01022110",
    "01022190",
    "01022911",
    "01022919",
    "01022990",
    "01023110",
    "01023190",
    "01023911",
    "01023919",
    "01023990",
    "01029000",
    "02011000",
    "02012010",
    "02012020",
    "02012090",
    "02013000",
    "02021000",
    "02022010",
    "02022020",
    "02022090",
    "02023000",
    "02061000",
    "02062100",
    "02062200",
    "02062910",
    "02062990",
    "16025000",
    "41011000",
    "41012010",
    "41012020",
    "41012030",
    "41012090",
    "41013000",
    "41014000",
]

# 巴西 SECEX 响应列映射
_RENAME_MAP = {
    "ncm": "ncm",
    "state": "state_es",
    "country": "country_code",
    "metricFOB": "value_usd",
    "metricKG": "weight_kg",
    "metricFreight": "freight_usd",
    "metricInsurance": "insurance_usd",
    "metricQuantity": "qty_stat",
    "via": "transport_es",
    "urf": "customs_office_es",
    "year": "year",
    "monthNumber": "month",
    "flow": "flow_es",
}


async def fetch_brazil_secex(
    source_db_path: str,
    start_year: int = 2018,
    end_year: int | None = None,
) -> dict:
    """从 SECEX API 拉取巴西牛肉贸易数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        start_year: 起始年份
        end_year: 结束年份，None = 当前年份

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import sqlite3

    if end_year is None:
        end_year = datetime.now().year

    client = HttpClient(delay=1.0, max_retries=5, timeout=60)
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    # 确保 fetch_state 表存在
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    for yr in range(start_year, end_year + 1):
        for mo in range(1, 13):
            for ncm in CATTLE_NCM8:
                for flow in ("export", "import"):
                    slice_key = f"{yr}|{mo:02d}|{flow}|{ncm}"

                    # 检查断点
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        ("secex_brazil", "general", slice_key),
                    )
                    fs_row = cur.fetchone()
                    if fs_row and fs_row[0]:
                        total_skipped += 1
                        continue

                    try:
                        payload = await client.post_json(
                            f"{BASE_URL}/general/{flow}/{yr}",
                            json_body={
                                "month": [str(mo)],
                                "ncm": [ncm],
                            },
                        )

                        rows = payload.get("data", {}).get("list", [])
                        if not rows:
                            conn.execute(
                                "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                                "VALUES(?,?,?,1,0,datetime('now')) "
                                "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET completed=1,row_count=0,updated_at=datetime('now')",
                                ("secex_brazil", "general", slice_key),
                            )
                            conn.commit()
                            total_skipped += 1
                            continue

                        df = pd.DataFrame(rows)
                        df = df.rename(columns={k: v for k, v in _RENAME_MAP.items() if k in df.columns})
                        df["period"] = df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2)
                        df["hs6"] = df["ncm"].str[:6]
                        df["flow_zh"] = df["flow_es"].map(
                            {
                                "export": "出口",
                                "import": "进口",
                                "re-export": "再出口",
                                "re-import": "再进口",
                            }
                        )

                        n = 0
                        for _, row in df.iterrows():
                            record = {
                                "ncm": row.get("ncm"),
                                "hs6": row.get("hs6"),
                                "state_es": row.get("state_es"),
                                "transport_es": row.get("transport_es"),
                                "customs_office_es": row.get("customs_office_es"),
                                "country_es": row.get("country_code"),
                                "flow_es": row.get("flow_es"),
                                "flow_zh": row.get("flow_zh"),
                                "year": int(row.get("year", 0)),
                                "month": int(row.get("month", 0)),
                                "period": row.get("period"),
                                "value_usd": row.get("value_usd"),
                                "weight_kg": row.get("weight_kg"),
                                "qty_stat": row.get("qty_stat"),
                                "freight_usd": row.get("freight_usd"),
                                "insurance_usd": row.get("insurance_usd"),
                            }
                            _upsert_row(conn, "secex_trade", record)
                            n += 1

                        conn.execute(
                            "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                            "VALUES(?,?,?,1,?,datetime('now')) "
                            "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET completed=1,row_count=?,updated_at=datetime('now')",
                            ("secex_brazil", "general", slice_key, n, n),
                        )
                        conn.commit()
                        total_inserted += n

                        logger.debug("secex %d-%02d %s %s: %d rows", yr, mo, ncm, flow, n)

                    except Exception as e:
                        logger.warning("secex %d-%02d %s %s failed: %s", yr, mo, ncm, flow, e)
                        total_errors += 1

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _upsert_row(conn, table: str, row: dict) -> None:
    """逐行 upsert（简化版，与原始 CattleDB.upsert 语义一致）。"""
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
