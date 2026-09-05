import sqlite3, os

base = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global'
for db in ['cattle_mexico.db', 'cattle_paraguay.db']:
    p = os.path.join(base, db)
    if not os.path.exists(p):
        print(f'{db}: NOT FOUND')
        continue
    conn = sqlite3.connect(p)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'fetch_state%'")]
    print(f'=== {db} ===')
    for t in tables:
        try:
            n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            mx = conn.execute(f'SELECT MAX(date) FROM "{t}"').fetchone()[0]
            print(f'  {t}: rows={n} max_date={mx}')
        except Exception as e:
            print(f'  {t}: ERR {e}')
    conn.close()
