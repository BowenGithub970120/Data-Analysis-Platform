import sqlite3, os

base = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global'
for db in ['cattle_mexico.db', 'cattle_paraguay.db']:
    p = os.path.join(base, db)
    conn = sqlite3.connect(p)
    print(f'=== {db} ===')
    for t in ['mexico_slaughter', 'paraguay_slaughter']:
        try:
            rows = conn.execute(f'SELECT date, source, COUNT(*) FROM "{t}" GROUP BY source, date ORDER BY date DESC LIMIT 12').fetchall()
            print(f'  {t} (recent by source):')
            for r in rows:
                print(f'    {r}')
        except Exception as e:
            print(f'  {t}: ERR {e}')
    conn.close()
