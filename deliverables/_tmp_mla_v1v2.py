import sqlite3

conn = sqlite3.connect("data/cattle_global/cattle_mla.db")
pairs = [
    ("mla_report1_exports", "report1_exports"),
    ("mla_report3_slaughter_prod", "report3_slaughter_prod"),
    ("mla_report4_yardings", "report4_saleyard_arrivals"),
    ("mla_report5_indicators_by_indicator", "report5_indicators_by_indicator"),
    ("mla_report10_nlrs_slaughter", "report10_nlrs_slaughter"),
    ("mla_report6_indicators_by_saleyard", "report6_indicators_by_saleyard"),
]
for v1, v2 in pairs:
    print(f"=== {v1} vs {v2}")
    for t in [v1, v2]:
        try:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)
            ).fetchone()
            if not exists:
                print(f"  {t}: NOT EXISTS")
                continue
            n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
            date_col = None
            for c in ["calendar_date", "report_date", "result_date", "indicator_date", "date"]:
                if c in cols:
                    date_col = c
                    break
            mx = conn.execute(f'SELECT MAX("{date_col}") FROM "{t}"').fetchone()[0] if date_col else "?"
            print(f"  {t}: rows={n} max({date_col})={mx}")
        except Exception as e:
            print(f"  {t}: ERR {e}")
conn.close()
