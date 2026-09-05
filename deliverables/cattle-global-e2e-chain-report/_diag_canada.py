"""诊断 canada collector 实际使用的 DB 路径与表结构。"""
import os
import sqlite3
import sys

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")

from backend.core.config import settings

print("=== settings.DB_PATHS (canada/climate) ===")
for k in ("canada", "climate"):
    print(f"  {k} -> {settings.DB_PATHS.get(k)}")

db = settings.DB_PATHS.get("canada")
print(f"\n=== canada DB: {db} (exists={os.path.exists(db)}) ===")
if db and os.path.exists(db):
    conn = sqlite3.connect(db)
    conn.text_factory = str
    for (t,) in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall():
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
        has_date = "date" in cols
        has_ref = "REF_DATE" in cols
        if has_date or has_ref:
            extra = ""
            if has_date:
                try:
                    r = conn.execute(
                        f'SELECT MAX("date") FROM "{t}" WHERE "date" > ?', ("2026-10-03",)
                    ).fetchone()
                    extra = f" | date>2026-10-03 -> {r[0]!r}" if r and r[0] else ""
                except Exception as e:
                    extra = f" | date query ERR {e}"
            print(f"  {t}: date={has_date} REF_DATE={has_ref}{extra}")
    conn.close()

print("\n=== crawl_checkpoint (canada) ===")
if db and os.path.exists(db):
    conn = sqlite3.connect(db)
    conn.text_factory = str
    try:
        for r in conn.execute(
            "SELECT table_name, incremental_column, last_key, total_rows FROM crawl_checkpoint ORDER BY table_name"
        ).fetchall():
            print("  ", r)
    except Exception as e:
        print("  ERR", e)
    conn.close()
