#!/usr/bin/env python3
import sqlite3, os

db_dir = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global'

# Check cattle_mla.db tables
mla_path = os.path.join(db_dir, 'cattle_mla.db')
conn = sqlite3.connect(mla_path)
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = [r[0] for r in cur.fetchall()]
print('=== cattle_mla.db tables ===')
for t in tables:
    cur.execute(f'SELECT COUNT(*) FROM "{t}"')
    cnt = cur.fetchone()[0]
    print(f'  {t}: {cnt} rows')
conn.close()

# Check cattle_europe.db for euro_price_idx and comext_beef_trade
print()
euro_path = os.path.join(db_dir, 'cattle_europe.db')
conn = sqlite3.connect(euro_path)
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = [r[0] for r in cur.fetchall()]
print('=== cattle_europe.db tables ===')
for t in tables:
    cur.execute(f'SELECT COUNT(*) FROM "{t}"')
    cnt = cur.fetchone()[0]
    print(f'  {t}: {cnt} rows')
conn.close()
