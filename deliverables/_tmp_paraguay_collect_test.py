"""端到端测试：运行 ParaguayCollector 全量采集，验证 SENACSA 数据写入。"""
import asyncio
import logging
import sqlite3
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from backend.src.apps.crawler.cattle_global.infrastructure.collectors.paraguay_collector import (
    ParaguayCollector,
)


async def main() -> None:
    collector = ParaguayCollector()
    result = await collector.collect(full_refresh=True)
    print(f"\n[RESULT] success={result.success} inserted={result.rows_inserted} "
          f"skipped={result.rows_skipped} errors={result.rows_errors}")
    print(f"[RESULT] error_message={result.error_message}")

    db = collector._source_db_path
    print(f"\n[DB] {db}")
    conn = sqlite3.connect(db)
    try:
        rows = conn.execute(
            "SELECT date, species, category, head_count, carcass_weight_kg, source "
            "FROM paraguay_slaughter ORDER BY date"
        ).fetchall()
        print(f"[DB] paraguay_slaughter rows={len(rows)}")
        for r in rows:
            print(f"    {r[0]} | {r[1]} | {r[2]} | heads={r[3]} | kg={r[4]} | src={r[5]}")
        src_counts = conn.execute(
            "SELECT source, COUNT(*) FROM paraguay_slaughter GROUP BY source"
        ).fetchall()
        print(f"[DB] source distribution: {src_counts}")
        last = conn.execute(
            "SELECT MAX(date) FROM paraguay_slaughter"
        ).fetchone()[0]
        print(f"[DB] MAX(date)={last}")
    finally:
        conn.close()


if __name__ == "__main__":
    asyncio.run(main())
