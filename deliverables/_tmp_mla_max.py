import sqlite3

p = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(p)
checks = [
    ("mla_report1_exports", "result_date"),
    ("mla_report3_slaughter_prod", "report_date"),
    ("mla_report4_yardings", "report_date"),
    ("mla_report5_indicators_by_indicator", "calendar_date"),
    ("mla_report6_indicators_by_saleyard", "calendar_date"),
    ("mla_report7_global_cattle", "indicator_date"),
    ("mla_report8_us_domestic", "indicator_date"),
    ("mla_report9_us_import", "indicator_date"),
    ("mla_report10_nlrs_slaughter", "result_date"),
    ("report3_slaughter_prod", "report_date"),
    ("report4_saleyard_arrivals", "result_date"),
    ("report2_herd", "financial_year"),
]
for t, dc in checks:
    n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    mx = conn.execute(f"SELECT MAX({dc}) FROM {t}").fetchone()[0]
    print(f"{t}: rows={n} max_{dc}={mx}")
conn.close()
