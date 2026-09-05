import sqlite3, os
base = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global'
for dbname, tables in [('cattle_mexico.db', ['mexico_slaughter','mexico_exports']), ('cattle_paraguay.db', ['paraguay_slaughter','paraguay_exports'])]:
    conn = sqlite3.connect(os.path.join(base, dbname))
    for t in tables:
        try:
            cnt = conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info({t})').fetchall()]
            mx = conn.execute(f'SELECT MAX(date) FROM {t}').fetchone()[0]
            print(f'{dbname}.{t}: rows={cnt} max_date={mx} cols={cols[:8]}')
        except Exception as e:
            print(f'{dbname}.{t}: ERR {e}')
    conn.close()
