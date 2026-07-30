import sqlite3, os

BASE = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global"

targets = {
    "cattle_brazil.db": ["secex_trade"],
    "cattle_japan.db": ["japan_production", "japan_imports", "japan_estat_production", "japan_estat_trade"],
    "cattle_mexico.db": ["mexico_exports", "mexico_slaughter"],
    "cattle_paraguay.db": ["paraguay_exports", "paraguay_slaughter"],
    "cattle_korea.db": ["korea_imports", "korea_hanwoo"],
    "cattle_south_africa.db": ["south_africa_exports", "south_africa_slaughter"],
}

def inspect(db, tbl):
    path = os.path.join(BASE, db)
    if not os.path.exists(path):
        print(f"  [MISSING DB] {db}")
        return
    con = sqlite3.connect(path)
    cur = con.cursor()
    # does table exist?
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tbl,))
    if not cur.fetchone():
        print(f"  [TABLE NOT EXIST] {db}::{tbl}")
        con.close()
        return
    print(f"=== {db}::{tbl} ===")
    cur.execute(f"PRAGMA table_info('{tbl}')")
    cols = cur.fetchall()
    print("  COLUMNS:", [c[1] for c in cols])
    cur.execute(f"SELECT COUNT(*) FROM '{tbl}'")
    n = cur.fetchone()[0]
    print(f"  ROW_COUNT: {n}")
    cur.execute(f"SELECT * FROM '{tbl}' LIMIT 3")
    rows = cur.fetchall()
    colnames = [c[1] for c in cols]
    for i, r in enumerate(rows):
        print(f"  SAMPLE{i}:", dict(zip(colnames, r)))
    con.close()

for db, tbls in targets.items():
    for t in tbls:
        inspect(db, t)
    print()
