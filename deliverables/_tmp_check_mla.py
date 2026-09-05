import sqlite3, os

p = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db'
conn = sqlite3.connect(p)
tables = [r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' "
    "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'fetch_state%'")]
print('=== cattle_mla.db ===')
for t in sorted(tables):
    try:
        n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        # 尝试常见日期列
        date_col = None
        for c in ['calendar_date', 'report_date', 'result_date', 'date']:
            try:
                conn.execute(f'SELECT MAX({c}) FROM "{t}"').fetchone()
                date_col = c
                break
            except Exception:
                continue
        mx = conn.execute(f'SELECT MAX({date_col}) FROM "{t}"').fetchone()[0] if date_col else 'N/A'
        print(f'  {t}: rows={n} max({date_col})={mx}')
    except Exception as e:
        print(f'  {t}: ERR {e}')
conn.close()
