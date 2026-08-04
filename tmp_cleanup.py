"""清理 Google Finance 写入的脏数据"""
import sqlite3
conn = sqlite3.connect(r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db')

# Show what's in there
for sym in ["JBSS3.SA", "MRFG3.SA", "BEEF3.SA", "BVMF:MRFG3"]:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r}')

# Clean bad rows
conn.execute("DELETE FROM b3_beef_stocks WHERE date LIKE '%gtag%'")
conn.execute("DELETE FROM b3_beef_stocks WHERE symbol = 'BVMF:MRFG3'")
conn.commit()

# Re-verify
print("\nAfter cleanup:")
for sym in ["JBSS3.SA", "MRFG3.SA", "BEEF3.SA"]:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
    if r[0] > 0:
        rows = conn.execute("SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)).fetchall()
        for r2 in rows:
            print(f'  {r2}')

conn.close()
