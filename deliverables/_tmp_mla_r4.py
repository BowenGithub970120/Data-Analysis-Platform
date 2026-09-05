import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
# mla_report4_yardings 结构
cols = [r[1] for r in conn.execute("PRAGMA table_info(mla_report4_yardings)").fetchall()]
print("mla_report4_yardings cols:", cols)
rows = conn.execute("SELECT * FROM mla_report4_yardings LIMIT 3").fetchall()
for r in rows:
    print(" ", r)
# report4_saleyard_arrivals (v2) 结构
cols2 = [r[1] for r in conn.execute("PRAGMA table_info(report4_saleyard_arrivals)").fetchall()]
print("\nreport4_saleyard_arrivals cols:", cols2)
r2 = conn.execute("SELECT * FROM report4_saleyard_arrivals LIMIT 2").fetchall()
for r in r2:
    print(" ", r)
conn.close()