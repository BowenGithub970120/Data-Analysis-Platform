import sqlite3, os

data_dir = r"C:\Users\Scarcity\Desktop\Data-analysis\data"
dbs = ["shipping_freight.db", "shipping_excel.db"]

for db_name in dbs:
    db_path = os.path.join(data_dir, db_name)
    if not os.path.exists(db_path):
        print(f"  {db_name}: NOT FOUND")
        continue
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    tables = cursor.fetchall()
    for (t,) in tables:
        try:
            cursor.execute(f'SELECT COUNT(*) FROM "{t}"')
            cnt = cursor.fetchone()[0]
        except:
            cnt = "ERROR"
        print(f"  {db_name}::{t} ({cnt} rows)")
    conn.close()
