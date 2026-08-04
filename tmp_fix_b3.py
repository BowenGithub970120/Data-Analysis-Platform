import sqlite3

db = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'
conn = sqlite3.connect(db)

# 删除 JBSS3.SA 和 MRFG3.SA 所有旧数据
for sym in ['JBSS3.SA', 'MRFG3.SA']:
    cur = conn.execute("DELETE FROM b3_beef_stocks WHERE symbol=?", (sym,))
    print(f'Deleted {cur.rowcount} rows for {sym}')

# 删除对应的 fetch_state，让全量刷新能从头开始
for sym in ['JBSS3.SA', 'MRFG3.SA']:
    conn.execute("DELETE FROM fetch_state WHERE dataset=?", (f'b3_beef_stocks_{sym}',))

conn.commit()

# 确认
for sym in ['JBSS3.SA', 'MRFG3.SA', 'BEEF3.SA']:
    row = conn.execute(
        "SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)
    ).fetchone()
    print(f'{sym}: {row}')

conn.close()
