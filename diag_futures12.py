import sqlite3
db = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db"
conn = sqlite3.connect(db)

print("=== b3_bgi_futures schema ===")
for r in conn.execute("PRAGMA table_info(b3_bgi_futures)"):
    print("  ", r[1], r[2])

print("\n=== distinct symbols + date range ===")
rows = conn.execute("""
    SELECT symbol, COUNT(*) n, MIN(refdate) mn, MAX(refdate) mx
    FROM b3_bgi_futures GROUP BY symbol ORDER BY symbol
""").fetchall()
print("total distinct symbols:", len(rows))
for r in rows:
    print(f"  {r[0]:12s} n={r[1]:5d}  {r[2]} -> {r[3]}")

print("\n=== total rows ===")
print("  ", conn.execute("SELECT COUNT(*) FROM b3_bgi_futures").fetchone()[0])
conn.close()
