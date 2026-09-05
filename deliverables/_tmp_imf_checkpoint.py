import sqlite3

db = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_global.db"
conn = sqlite3.connect(db)
print("--- imf_weo inserted_at distribution ---")
for r in conn.execute(
    "SELECT substr(inserted_at,1,10), COUNT(*) FROM imf_weo GROUP BY substr(inserted_at,1,10) ORDER BY 1 DESC LIMIT 10"
).fetchall():
    print(r)
print("--- max year per indicator ---")
for r in conn.execute(
    "SELECT indicator_code, MAX(year) FROM imf_weo GROUP BY indicator_code ORDER BY indicator_code"
).fetchall():
    print(r)
conn.close()
