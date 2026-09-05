import sqlite3
from pathlib import Path

p = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\_backups_faostat\cattle_paraguay_20260817_141926.db")
print("exists:", p.exists())
if p.exists():
    conn = sqlite3.connect(str(p))
    print("=== tables ===")
    for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        print(r[0])
    print("=== paraguay_slaughter schema ===")
    for r in conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='paraguay_slaughter'"):
        print(r[0])
    print("=== 2025 rows ===")
    for r in conn.execute(
        "SELECT * FROM paraguay_slaughter WHERE date LIKE '2025%' ORDER BY date"
    ):
        print(r)
    conn.close()
