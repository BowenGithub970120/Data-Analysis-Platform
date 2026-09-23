"""临时：运行新鲜度扫描并解析 JSON 汇总。"""

import json
import subprocess
import sys
from collections import Counter

cmd = [sys.executable, "-m", "backend.src.apps.crawler.cattle_global.scripts.freshness_scan"]
proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
out = proc.stdout.strip()
start = out.find("{")
data = json.loads(out[start:]) if start != -1 else None
if data is None:
    print("STDOUT:", out[-2000:])
    print("STDERR:", proc.stderr[-2000:])
    sys.exit(1)

items = data.get("items") or data.get("tables") or []
if not items:
    for k, v in data.items():
        if isinstance(v, list):
            items = v
            break

counter = Counter(i.get("status") for i in items)
crit = [i for i in items if i.get("status") == "CRIT"]
warn = [i for i in items if i.get("status") == "WARN"]
wl = [i for i in items if i.get("status") == "WHITELISTED"]
print(f"CRIT={len(crit)} WARN={len(warn)} WHITELISTED={len(wl)} OK={counter.get('OK', 0)}")
for i in crit:
    print("CRIT:", i.get("source"), i.get("table"), i.get("reason"))
for i in warn:
    print("WARN:", i.get("source"), i.get("table"), i.get("reason"))
print("\n=== 关注表 ===")
for i in items:
    if i.get("table") in ("ibge_slaughter_state", "imf_weo"):
        print(
            f"{i.get('source')}.{i.get('table')} | max={i.get('max_date')} | status={i.get('status')} | {i.get('reason')}"
        )
print("exit_code:", proc.returncode)
