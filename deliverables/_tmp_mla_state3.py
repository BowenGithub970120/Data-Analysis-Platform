"""查看 MLA fetch_state_v2 各 report 记录。"""
import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
try:
    rows = conn.execute("SELECT report_id, from_date, to_date, completed, row_count, last_data_date, updated_at FROM fetch_state_v2 ORDER BY report_id").fetchall()
    for r in rows:
        print(f"report{r[0]}: {r[1]} ~ {r[2]} completed={r[3]} rows={r[4]} last={r[5]} updated={r[6]}")
except Exception as e:
    print(f"ERR: {e}")
conn.close()
