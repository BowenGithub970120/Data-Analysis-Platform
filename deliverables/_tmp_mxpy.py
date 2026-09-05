"""检查 mexico/paraguay DB 当前状态。"""
import sqlite3
import os

base = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global"

for db in ["cattle_mexico.db", "cattle_paraguay.db"]:
    path = os.path.join(base, db)
    print(f"=== {db} ===")
    if not os.path.exists(path):
        print("  DB NOT FOUND")
        continue
    conn = sqlite3.connect(path)
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print(f"  tables: {tables}")
    for t in tables:
        if t.startswith("sqlite"):
            continue
        try:
            n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')]
            date_cols = [c for c in cols if "date" in c.lower() or "year" in c.lower()]
            print(f"  {t}: rows={n} cols={cols[:8]}")
            for c in date_cols[:3]:
                try:
                    mx = conn.execute(f'SELECT MAX("{c}") FROM "{t}"').fetchone()[0]
                    print(f"    MAX({c}) = {mx}")
                except Exception as e:  # noqa: BLE001
                    print(f"    MAX({c}) ERR {e}")
        except Exception as e:  # noqa: BLE001
            print(f"  {t}: ERR {e}")
    conn.close()
    print()
