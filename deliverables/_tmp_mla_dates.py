"""检查 MLA 各表最新日期 + fetch_state_v2 + 适配器写入路径。"""
import sqlite3

conn = sqlite3.connect(r"data\cattle_global\cattle_mla.db")

print("=== fetch_state_v2 (最近 15 条) ===")
try:
    rows = conn.execute(
        "SELECT report_id, from_date, to_date, completed, row_count, last_data_date, updated_at "
        "FROM fetch_state_v2 ORDER BY updated_at DESC LIMIT 15"
    ).fetchall()
    for r in rows:
        print("  ", r)
except Exception as e:  # noqa: BLE001
    print("  ERR", e)

print()
print("=== 各表最新日期 ===")
tables = [
    "mla_report10_nlrs_slaughter", "mla_report1_exports", "mla_report3_slaughter_prod",
    "mla_report4_yardings", "mla_report5_indicators_by_indicator", "mla_report6_indicators_by_saleyard",
    "mla_report7_global_cattle", "mla_report8_us_domestic", "mla_report9_us_import",
    "report3_slaughter_prod", "report4_saleyard_arrivals",
]
date_cols = {
    "mla_report10_nlrs_slaughter": "result_date",
    "mla_report1_exports": "result_date",
    "mla_report3_slaughter_prod": "report_date",
    "mla_report4_yardings": "report_date",
    "mla_report5_indicators_by_indicator": "calendar_date",
    "mla_report6_indicators_by_saleyard": "calendar_date",
    "mla_report7_global_cattle": "indicator_date",
    "mla_report8_us_domestic": "indicator_date",
    "mla_report9_us_import": "indicator_date",
    "report3_slaughter_prod": "report_date",
    "report4_saleyard_arrivals": "result_date",
}
for t in tables:
    dc = date_cols[t]
    try:
        mx = conn.execute(f'SELECT MAX("{dc}") FROM "{t}"').fetchone()[0]
        mn = conn.execute(f'SELECT MIN("{dc}") FROM "{t}"').fetchone()[0]
        n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        print(f"  {t}: rows={n} min={mn} max={mx}")
    except Exception as e:  # noqa: BLE001
        print(f"  {t}: ERR {e}")
