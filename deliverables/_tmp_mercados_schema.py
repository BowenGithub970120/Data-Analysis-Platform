import sqlite3

conn = sqlite3.connect(r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_uruguay.db")
cur = conn.execute("SELECT sql FROM sqlite_master WHERE name='inac_exportacion_mercados'")
print("SCHEMA:", cur.fetchone()[0])
print("\n--- 样例 2019/2020/2025/2026 市场维度 ---")
rows = conn.execute(
    "SELECT DISTINCT mercado, valor FROM inac_exportacion_mercados WHERE year IN (2019,2020) ORDER BY mercado"
).fetchall()
[print(r) for r in rows]
print("\n--- 各年 MAX(month) ---")
[print(r) for r in conn.execute(
    "SELECT year, MAX(month) FROM inac_exportacion_mercados GROUP BY year ORDER BY year DESC LIMIT 10"
).fetchall()]
print("\n--- 2026 现有行数 ---")
print(conn.execute("SELECT COUNT(*), MAX(month) FROM inac_exportacion_mercados WHERE year=2026").fetchone())
print("\n--- 2026-05 dolares 参考（8大市场） ---")
[print(r) for r in conn.execute(
    "SELECT mercado, value FROM inac_exportacion_mercados WHERE year=2026 AND month=5 AND valor='dolares' ORDER BY mercado"
).fetchall()]
conn.close()