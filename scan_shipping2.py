import sqlite3, os

path = r"C:\Users\Scarcity\Desktop\Data-analysis\data\app\shipping_freight.db"
conn = sqlite3.connect(path)
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
tables = cursor.fetchall()
for (t,) in tables:
    try:
        cursor.execute(f'SELECT COUNT(*) FROM "{t}"')
        cnt = cursor.fetchone()[0]
        print(f"  {t} ({cnt} rows)")
    except:
        print(f"  {t} (ERROR)")
conn.close()
