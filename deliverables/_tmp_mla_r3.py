import sqlite3

conn = sqlite3.connect("data/cattle_global/cattle_mla.db")
cols = [r[1] for r in conn.execute("PRAGMA table_info(mla_report3_slaughter_prod)").fetchall()]
print("report3 cols:", cols)
# 查看所有含 date 的列
date_cols = [c for c in cols if "date" in c.lower()]
print("date cols:", date_cols)
for c in date_cols:
    mx = conn.execute(f'SELECT MAX("{c}") FROM mla_report3_slaughter_prod').fetchone()[0]
    print(f"  MAX({c}) = {mx}")
# 最新几行
print("\nLatest rows (all cols):")
rows = conn.execute("SELECT * FROM mla_report3_slaughter_prod ORDER BY rowid DESC LIMIT 5").fetchall()
for r in rows:
    print(r)
conn.close()
