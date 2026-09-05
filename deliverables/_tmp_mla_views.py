"""检查 MLA 库是否有视图/触发器/映射，以及 v1 表是否被触发器写入。"""
import sqlite3

conn = sqlite3.connect(r"data\cattle_global\cattle_mla.db")

print("=== sqlite_master: views & triggers ===")
rows = conn.execute(
    "SELECT type, name, sql FROM sqlite_master WHERE type IN ('view','trigger')"
).fetchall()
for r in rows:
    print(f"  {r[0]}: {r[1]}")
    print(f"    {r[2]}")

print()
print("=== mla_report1_exports 最近 5 行 ===")
rows = conn.execute(
    'SELECT result_date, country_desc, meat_type_group_desc, weight_amt FROM mla_report1_exports ORDER BY result_date DESC LIMIT 5'
).fetchall()
for r in rows:
    print("  ", r)

print()
print("=== report3_slaughter_prod (v2) 最近 5 行 ===")
rows = conn.execute(
    'SELECT report_date, report_type, category, location_id, value_amt FROM report3_slaughter_prod ORDER BY report_date DESC LIMIT 5'
).fetchall()
for r in rows:
    print("  ", r)

print()
print("=== mla_report3_slaughter_prod (v1) 最近 5 行 ===")
rows = conn.execute(
    'SELECT report_date, report_type, category, location_id, value_amt FROM mla_report3_slaughter_prod ORDER BY report_date DESC LIMIT 5'
).fetchall()
for r in rows:
    print("  ", r)
