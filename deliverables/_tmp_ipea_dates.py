"""查看 IPEA 各表日期分布，判断发布节奏。"""
import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db"
conn = sqlite3.connect(db)
for t in ["ipea_abate12_abpebo12", "ipea_ifs12_beefb12", "ipea_deral12_prbgo12"]:
    print(f"\n===== {t} =====")
    rows = conn.execute(f'SELECT refdate FROM "{t}" ORDER BY refdate DESC LIMIT 8').fetchall()
    print("  last 8:", [r[0] for r in rows])
    # 近12个月
    rows12 = conn.execute(f'SELECT refdate FROM "{t}" WHERE refdate >= "2025-01-01" ORDER BY refdate').fetchall()
    print("  since 2025:", [r[0] for r in rows12])
conn.close()
