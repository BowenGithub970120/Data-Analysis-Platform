"""等待爬取完成并显示结果"""

import json
import sys
import time
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, "backend")

from backend.src.apps.beef_crawler.schedulers.article_scheduler import get_status  # noqa: E402

print("等待爬取完成（最多 2 分钟）...")
print()

for i in range(60):
    time.sleep(2)
    status = get_status()
    elapsed = (i + 1) * 2
    state = status.get("state")
    running = status.get("running")
    last_result = status.get("last_result")
    last_run = status.get("last_run")

    print(f"[{elapsed}s] state={state}, running={running}, last_run={last_run}")

    if not running and last_result:
        print()
        print("=" * 60)
        print("爬取完成！")
        print("=" * 60)
        print(json.dumps(last_result, indent=2, ensure_ascii=False))
        break

    if not running and not last_result:
        start_error = status.get("start_error")
        print()
        print("=" * 60)
        print("爬取结束（无数据）")
        print(f"start_error: {start_error}")
        print("=" * 60)
        break
else:
    print()
    print("仍在运行中...")
