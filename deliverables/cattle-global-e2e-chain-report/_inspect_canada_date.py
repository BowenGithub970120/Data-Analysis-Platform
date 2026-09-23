"""检查 canada 各表的 date 列（FUTURE DATE 警告根因）与 farm_prices 最新 REF_DATE。"""

import sqlite3
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")
from backend.src.shared.core.config import settings  # noqa: E402

db = str(settings.DB_PATHS.get("canada"))
conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
try:
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'fetch_state' AND name != 'crawl_checkpoint' ORDER BY name"
        ).fetchall()
    ]
    print("=== canada 各表 date 列检查 ===")
    for t in tables:
        cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
        has_date = "date" in cols
        has_ref = "REF_DATE" in cols
        info = f"  {t:35s} date_col={'Y' if has_date else 'N'} REF_DATE={'Y' if has_ref else 'N'}"
        if has_date:
            try:
                mx = conn.execute(f'SELECT MAX(date) FROM "{t}"').fetchone()[0]
                info += f"  date_max={mx}"
            except Exception as e:
                info += f"  date_max=ERR({e})"
        if has_ref:
            try:
                mx = conn.execute(f'SELECT MAX(REF_DATE) FROM "{t}"').fetchone()[0]
                info += f"  REF_DATE_max={mx}"
            except Exception as e:
                info += f"  REF_DATE_max=ERR({e})"
        print(info)

    print("\n=== farm_prices 最新 REF_DATE 分布 ===")
    for r in conn.execute(
        "SELECT REF_DATE, COUNT(*) FROM farm_prices GROUP BY REF_DATE ORDER BY REF_DATE DESC LIMIT 5"
    ).fetchall():
        print("  ", r)
finally:
    conn.close()
