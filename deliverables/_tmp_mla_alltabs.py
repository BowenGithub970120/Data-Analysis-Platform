import sqlite3

conn = sqlite3.connect("data/cattle_global/cattle_mla.db")
# 列出所有表
rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
print("ALL TABLES:")
for (n,) in rows:
    print(f"  {n}")
conn.close()