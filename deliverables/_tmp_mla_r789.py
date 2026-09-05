import sqlite3
db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
for t in ["mla_report7_global_cattle","mla_report8_us_domestic","mla_report9_us_import"]:
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})").fetchall()]
    print(f"{t}: {cols}")
    for dc in cols:
        if "date" in dc.lower() or "week" in dc.lower():
            try:
                mx = conn.execute(f"SELECT MAX({dc}) FROM {t}").fetchone()[0]
                print(f"    {dc}: max={mx}")
            except Exception as e:
                print(f"    {dc}: ERR {e}")
conn.close()
