import sqlite3

p = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(p)
print("=== fetch_state_v2 ===")
rows = conn.execute(
    "SELECT report_id, from_date, to_date, completed, row_count, last_data_date, updated_at "
    "FROM fetch_state_v2 ORDER BY report_id, updated_at DESC"
).fetchall()
for r in rows:
    print("  ", r)
conn.close()
