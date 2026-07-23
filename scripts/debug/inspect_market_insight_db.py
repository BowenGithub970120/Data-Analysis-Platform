import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent.parent / "database/data/market_insight.db"
conn = sqlite3.connect(DB)
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
print("TABLES", cur.fetchall())
cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name")
for name, sql in cur.fetchall():
    print("\nTABLE", name)
    print(sql)
