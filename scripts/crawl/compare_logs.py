import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, "backend")
import json  # noqa: E402
import sqlite3  # noqa: E402

from backend.src.apps.industry_news_crawler.infrastructure.config import DB_PATH  # noqa: E402

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("SELECT id, detail FROM crawl_logs WHERE id IN (204, 205, 206)")
for r in cur.fetchall():
    print(f"=== ID {r[0]} ===")
    try:
        d = json.loads(r[1])
        print(json.dumps(d, indent=2, ensure_ascii=False))
    except Exception:
        print(r[1])
    print()
conn.close()
