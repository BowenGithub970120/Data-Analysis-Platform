import sqlite3

conn = sqlite3.connect(r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_argentina.db")
print("=== magyp 相关表 ===")
for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'magyp%' ORDER BY name"
).fetchall():
    print(" ", r[0])

for tbl in ["magyp_industry_indicators", "magyp_cattle_slaughter", "magyp_cattle_price",
            "magyp_monthly_summary", "magyp_mercosur_price", "magyp_international_price"]:
    try:
        cnt = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        # 找时间列
        cols = [c[1] for c in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
        date_cols = [c for c in cols if c.lower() in ("period", "fecha", "date", "periodo", "year", "mes", "month", "anio", "año")]
        maxinfo = ""
        for dc in date_cols:
            try:
                mx = conn.execute(f"SELECT MAX({dc}) FROM {tbl}").fetchone()[0]
                maxinfo += f" {dc}={mx}"
            except Exception:
                pass
        print(f"{tbl}: rows={cnt} |{maxinfo}")
    except Exception as e:
        print(f"{tbl}: ERROR {e}")
conn.close()