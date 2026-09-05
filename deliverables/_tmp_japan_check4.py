import sqlite3

for db in [r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_japan.db",
           r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_global.db"]:
    print(f"\n===== {db} =====")
    conn = sqlite3.connect(db)
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    print("tables:", tables)
    for t in tables:
        if "estat" in t.lower() or "japan" in t.lower():
            try:
                cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
                date_col = None
                for c in ["date", "refdate", "period", "year", "month", "survey_date"]:
                    if c in cols:
                        date_col = c
                        break
                cnt = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                if date_col:
                    mx = conn.execute(f'SELECT MAX("{date_col}") FROM "{t}"').fetchone()[0]
                    print(f"  {t}: rows={cnt} date_col={date_col} max={mx}")
                else:
                    print(f"  {t}: rows={cnt} cols={cols[:10]}")
            except Exception as e:
                print(f"  {t}: ERR {e}")
    conn.close()
