import sqlite3, os

# MLA data
db = sqlite3.connect(r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db")
cur = db.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = [r[0] for r in cur.fetchall()]
print("cattle_mla.db tables:")
for t in tables:
    print(f"  {t}")

# MLA report tables with date columns
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'mla_report%' ORDER BY name")
tables = [r[0] for r in cur.fetchall()]
print(f"\nMLA report tables ({len(tables)}):")
for t in tables:
    count = cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
    # Find date column
    cur.execute(f"PRAGMA table_info([{t}])")
    cols = cur.fetchall()
    date_col = None
    for c in cols:
        cn = c[1].lower()
        if any(kw in cn for kw in ['date', 'year']):
            date_col = c[1]
            break
    if date_col:
        max_val = cur.execute(f'SELECT MAX([{date_col}]) FROM [{t}]').fetchone()[0]
        print(f"  {t}: MAX({date_col})={max_val}, COUNT={count}")
    else:
        print(f"  {t}: no date column, COUNT={count}")

# Check fetch_state_v2
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state_v2'")
if cur.fetchone():
    print("\nfetch_state_v2:")
    cur.execute("SELECT source, report_id, from_date, to_date, completed, last_data_date, updated_at FROM fetch_state_v2 ORDER BY report_id")
    for r in cur.fetchall():
        print(f"  source={r[0]}, report_id={r[1]}, from={r[2]}, to={r[3]}, completed={r[4]}, last_date={r[5]}, updated={r[6]}")

db.close()
