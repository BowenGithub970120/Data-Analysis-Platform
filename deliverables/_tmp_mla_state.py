"""检查 MLA 库 fetch_state 历史 + 各表最近写入情况。"""
import sqlite3

conn = sqlite3.connect(r"data\cattle_global\cattle_mla.db")

print("=== _fetch_state (v1) ===")
try:
    rows = conn.execute("SELECT * FROM _fetch_state ORDER BY rowid DESC LIMIT 10").fetchall()
    for r in rows:
        print("  ", r)
except Exception as e:  # noqa: BLE001
    print("  ERR", e)

print()
print("=== fetch_state_v1_backup ===")
try:
    rows = conn.execute("SELECT * FROM fetch_state_v1_backup ORDER BY rowid DESC LIMIT 10").fetchall()
    for r in rows:
        print("  ", r)
except Exception as e:  # noqa: BLE001
    print("  ERR", e)

print()
print("=== 各表 rowid 范围（判断最近写入）===")
for t in ["mla_report1_exports", "mla_report3_slaughter_prod", "mla_report6_indicators_by_saleyard",
          "mla_report7_global_cattle", "mla_report8_us_domestic", "mla_report9_us_import",
          "mla_report10_nlrs_slaughter", "mla_report5_indicators_by_indicator",
          "report3_slaughter_prod", "report4_saleyard_arrivals"]:
    try:
        mx = conn.execute(f'SELECT MAX(rowid) FROM "{t}"').fetchone()[0]
        n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        print(f"  {t}: rows={n} max_rowid={mx}")
    except Exception as e:  # noqa: BLE001
        print(f"  {t}: ERR {e}")
