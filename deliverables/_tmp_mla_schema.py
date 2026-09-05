import sqlite3

p = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(p)
for t in [
    "mla_report1_exports",
    "mla_report3_slaughter_prod",
    "mla_report4_yardings",
    "mla_report5_indicators_by_indicator",
    "mla_report6_indicators_by_saleyard",
    "mla_report7_global_cattle",
    "mla_report8_us_domestic",
    "mla_report9_us_import",
    "mla_report10_nlrs_slaughter",
    "report3_slaughter_prod",
    "report4_saleyard_arrivals",
    "report2_herd",
]:
    print(f"=== {t}")
    try:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]
        print("  cols:", cols)
        row = conn.execute(f"SELECT * FROM {t} LIMIT 1").fetchone()
        print("  sample:", row)
    except Exception as e:
        print("  ERR", e)
conn.close()
