import sqlite3
import os

for db in ["cattle_mexico.db", "cattle_paraguay.db"]:
    p = os.path.join(r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global", db)
    if not os.path.exists(p):
        print(db, "NOT FOUND")
        continue
    conn = sqlite3.connect(p)
    tabs = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print("===", db, "===")
    for t in tabs:
        if t.startswith("mexico") or t.startswith("paraguay"):
            cols = [c[1] for c in conn.execute(f"PRAGMA table_info({t})")]
            n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            mx = None
            if "date" in cols:
                mx = conn.execute(f"SELECT MAX(date) FROM {t}").fetchone()[0]
            print(f"  {t}: rows={n} max_date={mx} cols={cols}")
    conn.close()
