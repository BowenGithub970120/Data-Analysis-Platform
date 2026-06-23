import os
import sqlite3

os.chdir(r"c:\Users\Scarcity\Desktop\Data-analysis")
conn = sqlite3.connect(r"database\data\unified.db")
conn.row_factory = sqlite3.Row
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print("tables:", [t["name"] for t in tables])
try:
    count = conn.execute("SELECT COUNT(*) FROM monitor_alerts").fetchone()[0]
    print("monitor_alerts count:", count)
    rows = conn.execute(
        "SELECT id, name, status, severity, created_at, triggered_at FROM monitor_alerts ORDER BY id DESC LIMIT 5"
    ).fetchall()
    for r in rows:
        print(dict(r))
except Exception as e:
    print("err:", e)
conn.close()
