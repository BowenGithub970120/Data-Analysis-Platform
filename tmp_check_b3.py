import sqlite3

db = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'
conn = sqlite3.connect(db)

for sym in ['JBSS3.SA', 'MRFG3.SA', 'BEEF3.SA']:
    row = conn.execute(
        "SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)
    ).fetchone()
    print(f'{sym}: {row[0]} rows, {row[1]} ~ {row[2]}')
    rows = conn.execute(
        "SELECT date, open, high, low, close, volume FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 5",
        (sym,),
    ).fetchall()
    for r in rows:
        print(f'  {r}')

conn.close()
