import sqlite3

for db, tables in [
    (
        "data/cattle_global/cattle_japan.db",
        [
            "japan_estat_slaughter",
            "japan_estat_production",
            "japan_estat_price",
            "japan_estat_inventory",
            "japan_estat_trade",
        ],
    ),
    ("data/cattle_global/cattle_mla.db", None),
]:
    conn = sqlite3.connect(db)
    print("====", db)
    if tables:
        for t in tables:
            try:
                n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                mx = conn.execute(f"SELECT MAX(date) FROM {t}").fetchone()[0]
                print(f"  {t}: rows={n} max_date={mx}")
            except Exception as e:
                print(f"  {t}: ERR {e}")
    else:
        tabs = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'crawl_%' AND name NOT LIKE '_%'"
            ).fetchall()
        ]
        print("  tables:", tabs)
        for t in tabs:
            try:
                n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                mx = conn.execute(f"SELECT MAX(date) FROM {t}").fetchone()[0]
                print(f"  {t}: rows={n} max_date={mx}")
            except Exception as e:
                print(f"  {t}: ERR {e}")
    conn.close()
