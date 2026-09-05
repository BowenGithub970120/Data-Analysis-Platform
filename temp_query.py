import sqlite3, os

# IMF WEO - check tables and data
db = sqlite3.connect(r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_global.db")
cur = db.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = [r[0] for r in cur.fetchall()]
print("cattle_global.db tables:")
for t in tables:
    print(f"  {t}")

# IMF WEO data
cur.execute("SELECT MAX(year), COUNT(*) FROM imf_weo")
row = cur.fetchone()
print(f"\nimf_weo: MAX(year)={row[0]}, ROW_COUNT={row[1]}")
cur.execute("SELECT year, COUNT(*) FROM imf_weo GROUP BY year ORDER BY year")
for r in cur.fetchall():
    print(f"  year={r[0]}, count={r[1]}")

# Check fetch_state if exists
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state_v2'")
if cur.fetchone():
    print("\nfetch_state_v2 exists")
    cur.execute("SELECT source, report_id, from_date, to_date, completed, last_data_date, updated_at FROM fetch_state_v2 ORDER BY report_id")
    for r in cur.fetchall():
        print(f"  source={r[0]}, report_id={r[1]}, from={r[2]}, to={r[3]}, completed={r[4]}, last_date={r[5]}, updated={r[6]}")

db.close()
