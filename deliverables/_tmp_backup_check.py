import sqlite3
import os

for db in ["cattle_mexico_20260817_141924.db", "cattle_paraguay_20260817_141926.db"]:
    p = os.path.join(r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\_backups_faostat", db)
    if not os.path.exists(p):
        print(db, "NOT FOUND")
        continue
    conn = sqlite3.connect(p)
    tabs = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print("===", db, "===")
    for t in tabs:
        if "slaughter" in t or "export" in t or "hanwoo" in t or "import" in t:
            cols = [c[1] for c in conn.execute(f"PRAGMA table_info({t})")]
            n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            print(f"  {t}: rows={n} cols={cols}")
            if n:
                print("    sample:", conn.execute(f"SELECT * FROM {t} LIMIT 2").fetchall())
    conn.close()
