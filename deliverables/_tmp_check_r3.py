import sqlite3

p = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db'
conn = sqlite3.connect(p)
print('=== mla_report3_slaughter_prod 日期分布 ===')
rows = conn.execute(
    "SELECT report_date, COUNT(*) FROM mla_report3_slaughter_prod "
    "GROUP BY report_date ORDER BY report_date DESC LIMIT 15").fetchall()
for r in rows:
    print(' ', r)
print()
print('=== report_type / category 分布 ===')
rows = conn.execute(
    "SELECT report_type, category, COUNT(*) FROM mla_report3_slaughter_prod "
    "GROUP BY report_type, category ORDER BY COUNT(*) DESC LIMIT 15").fetchall()
for r in rows:
    print(' ', r)
conn.close()
