import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
for t, col in [("mla_report3_slaughter_prod", "report_date"), ("mla_report10_nlrs_slaughter", "result_date")]:
    try:
        row = conn.execute(f'SELECT MAX("{col}"), COUNT(*) FROM "{t}"').fetchone()
        print(f'{t}: max={row[0]} rows={row[1]}')
    except Exception as e:
        print(f'{t}: ERR {e}')
conn.close()