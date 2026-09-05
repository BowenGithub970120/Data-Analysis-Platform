import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_japan.db"
conn = sqlite3.connect(db)
for t in ["japan_estat_production", "japan_estat_slaughter", "japan_estat_price", "japan_estat_inventory", "japan_estat_trade"]:
    try:
        row = conn.execute(f'SELECT MAX(date), COUNT(DISTINCT date), COUNT(*) FROM "{t}"').fetchone()
        latest_dates = [r[0] for r in conn.execute(f'SELECT DISTINCT date FROM "{t}" ORDER BY date DESC LIMIT 5').fetchall()]
        print(f'{t}: max={row[0]} distinct_dates={row[1]} rows={row[2]} latest5={latest_dates}')
    except Exception as e:
        print(f'{t}: ERR {e}')
conn.close()