"""深查 canada date 列矛盾：checkpoint incremental_column + 实际列。"""

import sqlite3
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")
from backend.src.shared.core.config import settings  # noqa: E402

db = str(settings.DB_PATHS.get("canada"))
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
try:
    # checkpoint in source db
    print("=== crawl_checkpoint (canada) ===")
    try:
        for r in conn.execute(
            "SELECT source_name, table_name, last_key, incremental_column, total_rows, last_fetched FROM crawl_checkpoint ORDER BY table_name"
        ).fetchall():
            print(f"  {r[0]}/{r[1]:35s} inc_col={r[3]!r} last_key={r[2]!r} rows={r[4]} fetched={r[5]}")
    except Exception as e:
        print("  ERR", e)

    # full column list of farm_prices
    print("\n=== farm_prices 完整列 ===")
    for c in conn.execute("PRAGMA table_info(farm_prices)").fetchall():
        print(f"  {c[1]} ({c[2]})")

    # check if any canada table has a 'date' column at all
    print("\n=== 所有表是否有 date 列 ===")
    for t in [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]:
        cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
        if "date" in cols:
            mx = conn.execute(f'SELECT MAX(date) FROM "{t}"').fetchone()[0]
            print(f"  {t}: HAS date col, max={mx}")
finally:
    conn.close()
