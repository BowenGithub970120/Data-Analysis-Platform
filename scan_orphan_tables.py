import sqlite3, os, glob

data_dir = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global"
dbs = glob.glob(os.path.join(data_dir, "*.db"))
tables = []

for db_path in sorted(dbs):
    if "backup" in os.path.basename(db_path):
        continue
    db_name = os.path.basename(db_path)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '\\_%' ESCAPE '\\' ORDER BY name")
    for (t,) in cursor.fetchall():
        cursor.execute(f'SELECT COUNT(*) FROM "{t}"')
        cnt = cursor.fetchone()[0]
        if cnt > 0:
            tables.append((db_name, t, cnt))
    conn.close()

for db_name, t, cnt in tables:
    print(f"  {db_name}::{t} ({cnt} rows)")

print(f"\nTotal: {len(tables)} tables with data")
