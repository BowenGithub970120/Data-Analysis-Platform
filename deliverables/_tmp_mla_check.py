import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
DATE_COLS = ("calendar_date", "report_date", "result_date", "indicator_date", "date")
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'mla_%' ORDER BY name").fetchall()]
for t in tables:
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
    dc = [c for c in DATE_COLS if c in cols]
    try:
        if dc:
            expr = ", ".join(f'"{c}"' for c in dc)
            row = conn.execute(f'SELECT MAX(COALESCE({expr}, "")), COUNT(*) FROM "{t}"').fetchone()
            print(f'{t}: max={row[0]} rows={row[1]} datecols={dc}')
        else:
            row = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()
            print(f'{t}: rows={row[0]} datecols={dc} cols={cols[:8]}')
    except Exception as e:
        print(f'{t}: ERR {e}')
conn.close()