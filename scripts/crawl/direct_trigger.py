"""
直接调用 article_scheduler 触发爬取，绕过 API 认证
"""

import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

PROJECT_ROOT = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(PROJECT_ROOT, "backend"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "backend", "beef_crawler"))

LOG_FILE = os.path.join(PROJECT_ROOT, "crawl_trigger_log.txt")


def log(msg):
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


log("=== 直接触发爬取测试 ===")

# 验证超时值已更新
import inspect  # noqa: E402

from backend.src.apps.beef_crawler.schedulers.article_scheduler import _run_scrapy_subprocess  # noqa: E402

sig = inspect.signature(_run_scrapy_subprocess)
log(f"超时参数: {sig.parameters.get('timeout', '未找到')}")
log("函数源码片段:")
src = inspect.getsource(_run_scrapy_subprocess)
for line in src.split("\n")[:5]:
    log(f"  {line}")

# 直接运行 60 秒测试（只测试子进程能否正常启动）
log("\n=== 运行 60 秒快速测试 ===")
result = _run_scrapy_subprocess(timeout=60)
log(f"结果: {json.dumps(result, ensure_ascii=False)[:500]}")
log("完成")
