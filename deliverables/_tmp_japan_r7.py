import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_japan.db"
conn = sqlite3.connect(db)
print("== inventory 2025 行 ==")
for r in conn.execute("SELECT date, category, head_count FROM japan_estat_inventory WHERE date='2025-01-01' LIMIT 10").fetchall():
    print(" ", r)
print("== inventory 2024 行 ==")
for r in conn.execute("SELECT date, category, head_count FROM japan_estat_inventory WHERE date='2024-01-01' LIMIT 10").fetchall():
    print(" ", r)
print("== trade 2025 行 ==")
for r in conn.execute("SELECT date, flow, partner, product, quantity_kg, value_usd FROM japan_estat_trade WHERE date='2025-01-01' LIMIT 10").fetchall():
    print(" ", r)
conn.close()