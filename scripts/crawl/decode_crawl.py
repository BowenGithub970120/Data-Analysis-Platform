import sys
import warnings

warnings.filterwarnings("ignore")

sys.path.insert(0, "backend")
import json  # noqa: E402
import sqlite3  # noqa: E402

from backend.src.apps.beef_crawler.config import DB_PATH  # noqa: E402

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute('SELECT detail FROM crawl_logs WHERE status="success" ORDER BY id DESC LIMIT 1')
raw = cur.fetchone()[0]
conn.close()

# 去掉 emoji 再解析
import re  # noqa: E402

clean = re.sub(r"[\U00010000-\U0010ffff]", "", raw)
d = json.loads(clean)

total_scraped = 0
total_saved = 0
total_errors = 0

print("ID=204 各 Spider 详情:")
print(f"{'Spider':25s} {'爬取':>6} {'保存':>6} {'跳过':>6} {'错误':>6}  备注")
print("-" * 70)
for spider, stats in sorted(d.items()):
    if isinstance(stats, dict):
        scraped = stats.get("scraped", 0)
        items = stats.get("items", 0)
        errors = stats.get("errors", 0)
        skipped = scraped - items if scraped else 0
        err = (stats.get("error") or "")[:30]
        total_scraped += scraped
        total_saved += items
        total_errors += errors
        flag = " [NEW!]" if items > 0 else ""
        print(f"{spider:25s} {scraped:>6} {items:>6} {skipped:>6} {errors:>6}  {err}{flag}")

print("-" * 70)
print(f"{'总计':25s} {total_scraped:>6} {total_saved:>6} {total_scraped - total_saved:>6} {total_errors:>6}")
