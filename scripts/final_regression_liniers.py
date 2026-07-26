"""最终回归验证：修复后的 fetch_argentina_ipcva() Liniers POST 采集。

标记其他 6 个表为已完成，只让采集循环跑 Liniers。
"""

import asyncio
import logging
import sqlite3
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "backend"))
sys.path.insert(0, str(project_root))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger("final_regression")

IPCVA_TABLES = [
    "ipcva_avg_weights",
    "ipcva_consumer_prices",
    "ipcva_consumption",
    "ipcva_precios_gancho",
    "ipcva_precios_liniers",
    "ipcva_precios_pie",
    "ipcva_production",
]


async def main():
    db_path = str(project_root / "data" / "cattle_global" / "cattle_argentina.db")

    # ── 标记除 Liniers 外的所有表为已完成 ──
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    for tbl in IPCVA_TABLES:
        if tbl == "ipcva_precios_liniers":
            continue
        conn.execute(
            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'),'')",
            ("argentina_ipcva", tbl, "latest"),
        )
    conn.commit()
    conn.close()
    logger.info("Marked 6 non-Liniers tables as completed")

    # ── 调用修复后的采集函数 ──
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_ipcva import (
        fetch_argentina_ipcva,
    )

    logger.info("Calling fetch_argentina_ipcva()...")
    result = await fetch_argentina_ipcva(db_path, full_refresh=False)
    logger.info("Result: %s", result)

    # ── Step 3: 验证采集数据 ──
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    print("\n" + "=" * 60)
    print("=== Step 3: Data Verification ===")
    count = conn.execute("SELECT COUNT(*) as cnt FROM ipcva_precios_liniers").fetchone()
    count = count["cnt"] if count else 0
    print(f"  Row count: {count}")

    if count > 0:
        last5 = conn.execute(
            "SELECT period FROM ipcva_precios_liniers ORDER BY period DESC LIMIT 5"
        ).fetchall()
        print(f"  Last 5 (DESC): {[r['period'] for r in last5]}")

        first5 = conn.execute(
            "SELECT period FROM ipcva_precios_liniers ORDER BY period ASC LIMIT 5"
        ).fetchall()
        print(f"  First 5 (ASC): {[r['period'] for r in first5]}")

        col_info = conn.execute("PRAGMA table_info(ipcva_precios_liniers)").fetchall()
        print(f"  Columns ({len(col_info)}):")
        for ci in col_info:
            print(f"    {ci['name']} ({ci['type']})")

        sample = conn.execute("SELECT * FROM ipcva_precios_liniers LIMIT 1").fetchone()
        d = dict(sample)
        if "row_hash" in d:
            d["row_hash"] = d["row_hash"][:16] + "..."
        print(f"  Sample: {d}")
    else:
        print("  ❌ Table EMPTY")

    # ── Step 4: 验证 fetch_state ──
    print("\n=== Step 4: fetch_state Verification ===")
    fs = conn.execute(
        "SELECT * FROM fetch_state WHERE source='argentina_ipcva' AND dataset='ipcva_precios_liniers'"
    ).fetchall()

    if fs:
        for r in fs:
            print(f"  source={r['source']}")
            print(f"  dataset={r['dataset']}")
            print(f"  slice_key={r['slice_key']}")
            print(f"  completed={r['completed']}")
            print(f"  row_count={r['row_count']}")
            print(f"  updated_at={r['updated_at']}")
            print(f"  last_data_date='{r['last_data_date']}'")
            if r["last_data_date"] and r["row_count"] > 0:
                print("  ✅ fetch_state OK: last_data_date non-empty, row_count > 0")
            else:
                print("  ❌ fetch_state BAD")
    else:
        print("  ❌ No fetch_state record found")

    conn.close()

    # ── Step 6: Final Judgment ──
    print("\n" + "=" * 60)
    print("=== Final Judgment ===")
    issues = []

    # Data checks
    if count < 134:
        issues.append(f"Row count {count} < expected 134")
    if count == 0:
        issues.append("No data collected")
    if count > 0 and first5:
        if not str(first5[0]["period"]).startswith(("2001", "Ene-01")):
            issues.append(f"First period {first5[0]['period']} does not start at 2001")
    if count > 0 and last5:
        if not any("2012" in str(r["period"]) for r in last5):
            issues.append("Last 5 periods do not reach 2012")

    # fetch_state checks
    if not fs:
        issues.append("fetch_state record missing")
    elif not fs[0]["last_data_date"]:
        issues.append("fetch_state.last_data_date empty")
    elif fs[0]["row_count"] <= 0:
        issues.append("fetch_state.row_count <= 0")

    # Collection errors
    if result.get("errors", 0) > 0:
        issues.append(f"Collection had {result['errors']} errors")

    if issues:
        print(f"❌ IS_PASS: NO")
        for i in issues:
            print(f"   → {i}")
    else:
        print(f"✅ IS_PASS: YES — All checks passed")
        print(f"   Collected {count} rows, fetch_state OK")


if __name__ == "__main__":
    asyncio.run(main())
