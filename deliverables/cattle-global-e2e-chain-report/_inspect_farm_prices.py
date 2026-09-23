"""查看 canada farm_prices 表结构与最新日期。"""

import sqlite3
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")
from backend.src.shared.core.config import settings  # noqa: E402

db = str(settings.DB_PATHS.get("canada"))
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
try:
    cols = conn.execute("PRAGMA table_info(farm_prices)").fetchall()
    print("farm_prices columns:")
    for c in cols:
        print(f"  {c[1]} ({c[2]})")
    # sample row
    print("\nsample row:")
    for r in conn.execute("SELECT * FROM farm_prices LIMIT 3").fetchall():
        print(" ", r)
    # distinct date-ish columns
    for c in cols:
        cn = c[1]
        if any(k in cn.lower() for k in ["date", "year", "month", "ref", "period"]):
            try:
                mx = conn.execute(f'SELECT MAX("{cn}") FROM farm_prices').fetchone()[0]
                mn = conn.execute(f'SELECT MIN("{cn}") FROM farm_prices').fetchone()[0]
                print(f"\n  col {cn}: min={mn} max={mx}")
            except Exception as e:
                print(f"  col {cn}: ERR {e}")
finally:
    conn.close()
