"""检查 cattle_europe.db 中 agridata_raw_milk_prices 状态。"""
import sqlite3

conn = sqlite3.connect(r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_europe.db")
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%milk%'")]
print("milk tables:", tables)
for t in tables:
    n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')]
    print(f"\n=== {t}: rows={n} cols={cols[:10]}")
    date_cols = [c for c in cols if "date" in c.lower() or "year" in c.lower() or "month" in c.lower() or "week" in c.lower()]
    for c in date_cols[:5]:
        try:
            mx = conn.execute(f'SELECT MAX("{c}") FROM "{t}"').fetchone()[0]
            print(f"  MAX({c}) = {mx}")
        except Exception as e:  # noqa: BLE001
            print(f"  MAX({c}) ERR {e}")
