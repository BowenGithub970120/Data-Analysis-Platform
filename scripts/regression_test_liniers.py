"""回归验证：用修复后的 fetch_argentina_ipcva() 重新采集 Liniers 数据。

使用技巧：先标记其他 6 个 IPCVA 表为已完成，让采集循环只跑 Liniers。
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

logger = logging.getLogger("regression_test")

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

    # ── 技巧：标记除 Liniers 外的所有表为已完成 ──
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
    logger.info("Marked 6 non-Liniers tables as completed in fetch_state")

    # ── 调用修复后的采集函数 ──
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_ipcva import (
        fetch_argentina_ipcva,
    )

    logger.info("Calling fetch_argentina_ipcva()...")
    result = await fetch_argentina_ipcva(db_path, full_refresh=False)
    logger.info("Result: %s", result)

    # ── 验证 ──
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # Step 4: 验证 fetch_state
    print("\n=== Step 4: fetch_state verification ===")
    fs = conn.execute(
        "SELECT * FROM fetch_state WHERE source='argentina_ipcva' AND dataset='ipcva_precios_liniers'"
    ).fetchall()
    if fs:
        for r in fs:
            print(f"  source={r['source']}, dataset={r['dataset']}, slice_key={r['slice_key']}")
            print(f"  completed={r['completed']}, row_count={r['row_count']}")
            print(f"  updated_at={r['updated_at']}, last_data_date='{r['last_data_date']}'")
            if r["last_data_date"]:
                print("  ✅ last_data_date is NOT empty")
            else:
                print("  ❌ last_data_date is EMPTY")
    else:
        print("  ❌ No fetch_state record found")

    # Step 5: 验证数据
    print("\n=== Step 5: Data verification ===")
    count = conn.execute("SELECT COUNT(*) as cnt FROM ipcva_precios_liniers").fetchone()["cnt"]
    print(f"  Row count: {count}")

    if count > 0:
        last5 = conn.execute(
            "SELECT period FROM ipcva_precios_liniers ORDER BY period DESC LIMIT 5"
        ).fetchall()
        print(f"  Last 5 periods: {[r['period'] for r in last5]}")

        first5 = conn.execute(
            "SELECT period FROM ipcva_precios_liniers ORDER BY period LIMIT 5"
        ).fetchall()
        print(f"  First 5 periods: {[r['period'] for r in first5]}")

        col_info = conn.execute("PRAGMA table_info(ipcva_precios_liniers)").fetchall()
        print(f"  Columns ({len(col_info)}):")
        for ci in col_info:
            print(f"    {ci['name']} ({ci['type']})")

        # 显示样本数据
        sample = conn.execute("SELECT * FROM ipcva_precios_liniers LIMIT 2").fetchall()
        print("  Sample data:")
        for s in sample:
            d = dict(s)
            if "row_hash" in d:
                d["row_hash"] = d["row_hash"][:12] + "..."
            print(f"    {d}")
    else:
        print("  ❌ Table is EMPTY")

    conn.close()

    # Step 6: 最终判定
    print("\n=== Step 6: Final Judgment ===")
    issues = []
    if count < 134:
        issues.append(f"Row count {count} < expected 134")
    if not fs:
        issues.append("fetch_state record missing")
    elif not fs[0]["last_data_date"]:
        issues.append("last_data_date is empty")
    if result.get("errors", 0) > 0:
        issues.append(f"Collection had {result['errors']} errors")

    if issues:
        print(f"❌ IS_PASS: NO — Issues: {'; '.join(issues)}")
    else:
        print(f"✅ IS_PASS: YES — All checks passed")


if __name__ == "__main__":
    asyncio.run(main())
