"""查看 MLA report6 库内最近日期分布。"""
import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
rows = conn.execute('SELECT DISTINCT calendar_date FROM mla_report6_indicators_by_saleyard ORDER BY calendar_date DESC LIMIT 15').fetchall()
print("report6 last 15 distinct dates:")
for r in rows:
    print(f"  {r[0]}")
# 按indicator看最近日期
print("\nby indicator:")
for r in conn.execute('SELECT indicator_id, MAX(calendar_date), COUNT(*) FROM mla_report6_indicators_by_saleyard GROUP BY indicator_id ORDER BY indicator_id').fetchall():
    print(f"  ind={r[0]}: max={r[1]} rows={r[2]}")
conn.close()
