import sqlite3, os

base = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global'
for db, t in [('cattle_mexico.db', 'mexico_slaughter'), ('cattle_paraguay.db', 'paraguay_slaughter')]:
    p = os.path.join(base, db)
    conn = sqlite3.connect(p)
    print(f'=== {db}.{t} ===')
    cols = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
    print('  cols:', [c[1] for c in cols])
    rows = conn.execute(f'SELECT * FROM "{t}" ORDER BY date DESC LIMIT 8').fetchall()
    for r in rows:
        print('  ', r)
    conn.close()
