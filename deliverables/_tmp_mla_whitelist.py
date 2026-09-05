"""对比 MLA v1（mla_ 前缀）与 v2（无前缀）表，确认采集器/扫描应监控的表。"""
import sqlite3

conn = sqlite3.connect(r"data\cattle_global\cattle_mla.db")
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print("=== ALL TABLES ===")
for t in tables:
    print("  ", t)
print()

pairs = [
    ("mla_indicators", "indicators"),
    ("mla_report10_nlrs_slaughter", "report10_nlrs_slaughter"),
    ("mla_report1_exports", "report1_exports"),
    ("mla_report3_slaughter_prod", "report3_slaughter_prod"),
    ("mla_report4_yardings", "report4_saleyard_arrivals"),
    ("mla_report5_indicators_by_indicator", "report5_indicator_prices"),
    ("mla_report6_indicators_by_saleyard", "report6_prices_by_market"),
    ("mla_report7_global_cattle", "report7_global_prices"),
    ("mla_report8_us_domestic", "report8_us_domestic"),
    ("mla_report9_us_import", "report9_us_import"),
    ("mla_reports_index", "reports_index"),
    ("mla_saleyards", "saleyards"),
]


def info(t):
    try:
        n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')]
        return n, cols
    except Exception as e:  # noqa: BLE001
        return None, str(e)


for v1, v2 in pairs:
    n1, c1 = info(v1)
    n2, c2 = info(v2)
    print(f"{v1}: rows={n1} cols={c1[:6] if isinstance(c1, list) else c1}")
    print(f"{v2}: rows={n2} cols={c2[:6] if isinstance(c2, list) else c2}")
    print()
