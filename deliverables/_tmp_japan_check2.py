"""检查 japan_estat 各表当前状态。"""
import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_japan_estat.db"
conn = sqlite3.connect(db)
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'japan_estat%'").fetchall()]
for t in tables:
    try:
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
        date_col = None
        for c in ["date", "refdate", "period", "year", "month"]:
            if c in cols:
                date_col = c
                break
        cnt = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if date_col:
            mx = conn.execute(f'SELECT MAX("{date_col}") FROM "{t}"').fetchone()[0]
            print(f"{t}: rows={cnt} date_col={date_col} max={mx}")
        else:
            print(f"{t}: rows={cnt} cols={cols[:8]}")
    except Exception as e:
        print(f"{t}: ERR {e}")
conn.close()
