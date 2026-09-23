import sqlite3
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")
from backend.src.shared.core.config import settings

db = str(settings.DB_PATHS.get("canada"))
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
try:
    # 1) does date column exist?
    try:
        r = conn.execute('SELECT "date" FROM farm_prices LIMIT 3').fetchall()
        print("date col exists, sample:", r)
    except Exception as e:
        print("date col query ERR:", e)
    # 2) MAX(date) where date > threshold
    try:
        r = conn.execute('SELECT MAX("date") FROM farm_prices WHERE "date" > ?', ("2026-10-03",)).fetchone()
        print("MAX(date)>2026-10-03:", r)
    except Exception as e:
        print("MAX query ERR:", e)
    # 3) distinct date values
    try:
        r = conn.execute('SELECT DISTINCT "date" FROM farm_prices LIMIT 10').fetchall()
        print("distinct date:", r)
    except Exception as e:
        print("distinct ERR:", e)
    # 4) count rows where date is not null
    try:
        r = conn.execute('SELECT COUNT(*) FROM farm_prices WHERE "date" IS NOT NULL').fetchone()
        print("rows with date not null:", r)
    except Exception as e:
        print("count ERR:", e)
finally:
    conn.close()
