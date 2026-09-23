"""检查 canada / grain_futures 源 DB 当前状态。"""

import sqlite3
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")
from backend.src.shared.core.config import settings  # noqa: E402

for src in ["canada", "grain_futures"]:
    db = str(settings.DB_PATHS.get(src))
    print(f"\n=== {src} -> {db} ===")
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        # fetch_state
        try:
            rows = conn.execute(
                "SELECT dataset, completed, row_count, last_data_date, updated_at FROM fetch_state ORDER BY dataset"
            ).fetchall()
            print("  fetch_state:")
            for r in rows:
                print(f"    {r[0]:28s} completed={r[1]} rows={r[2]} last_date={r[3]} updated={r[4]}")
        except Exception as e:
            print("  fetch_state: ERR", e)

        # target tables
        if src == "canada":
            for tbl in ["farm_prices", "cattle_inventory", "cattle_supply_disp"]:
                try:
                    mx = conn.execute(f'SELECT MAX(date) FROM "{tbl}"').fetchone()[0]
                    cnt = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
                    print(f"  {tbl}: max_date={mx} rows={cnt}")
                except Exception as e:
                    print(f"  {tbl}: ERR {e}")
        else:
            for tbl in ["grain_futures"]:
                try:
                    mx = conn.execute(f'SELECT MAX(date) FROM "{tbl}"').fetchone()[0]
                    cnt = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
                    print(f"  {tbl}: max_date={mx} rows={cnt}")
                except Exception as e:
                    print(f"  {tbl}: ERR {e}")
    finally:
        conn.close()
