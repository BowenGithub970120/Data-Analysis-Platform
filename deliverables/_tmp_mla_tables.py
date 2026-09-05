"""检查 MLA 各 v1 表当前 max 日期。"""
import sqlite3

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'mla_%' ORDER BY name").fetchall()]
for t in tables:
    try:
        cnt = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})").fetchall()]
        date_cols = [c for c in cols if c.lower() in ("calendar_date","report_date","result_date","date","week_ending")]
        mx = None
        for dc in date_cols:
            try:
                v = conn.execute(f"SELECT MAX({dc}) FROM {t}").fetchone()[0]
                if v and (mx is None or v > mx):
                    mx = v
            except Exception:
                pass
        print(f"{t}: rows={cnt} max_date={mx} date_cols={date_cols}")
    except Exception as e:
        print(f"{t}: ERR {e}")
conn.close()
