import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
# 列出所有表
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
print("ALL TABLES:", tables)
# fetch_state_v2 内容
print("\n== fetch_state_v2 ==")
try:
    for r in conn.execute("SELECT report_id, from_date, to_date, completed, row_count, last_data_date FROM fetch_state_v2 ORDER BY report_id").fetchall():
        print(" ", r)
except Exception as e:
    print("ERR", e)
conn.close()