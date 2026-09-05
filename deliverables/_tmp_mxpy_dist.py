import sqlite3
import os

for db, tab in [("cattle_mexico.db", "mexico_slaughter"), ("cattle_paraguay.db", "paraguay_slaughter")]:
    p = os.path.join(r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global", db)
    conn = sqlite3.connect(p)
    cols = [c[1] for c in conn.execute(f"PRAGMA table_info({tab})")]
    print("===", db, tab, "cols=", cols, "===")
    rows = conn.execute(f"SELECT date, COUNT(*), MAX(head_count) FROM {tab} GROUP BY date ORDER BY date DESC LIMIT 8").fetchall()
    for r in rows:
        print("  ", r)
    conn.close()
