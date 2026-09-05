"""运行新鲜度扫描并汇总 CRIT / WHITELISTED 状态。"""
import json
import sys
import io

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from backend.src.apps.crawler.cattle_global.scripts import freshness_scan

# 捕获 print 输出
import contextlib


class Capture(list):
    def write(self, s):
        self.append(s)


buf = Capture()
with contextlib.redirect_stdout(buf):
    try:
        freshness_scan.main()
    except SystemExit:
        pass

out = "".join(buf)
try:
    d = json.loads(out)
except Exception as e:
    print("PARSE FAIL:", e)
    print(out[:3000])
    sys.exit(1)

print(f"CRIT={d['crit']} WARN={d['warn']} WHITELISTED={d['whitelisted']} OK={d['ok']} auto_expired={d.get('auto_expired_whitelist')}")
print("\n--- CRIT ---")
for r in d["tables"]:
    if r["status"] == "CRIT":
        print(f"  {r['source']}.{r['table']}: {r.get('reason')} max={r.get('max_date')} stale={r.get('staleness_days')}")
print("\n--- WHITELISTED ---")
for r in d["tables"]:
    if r["status"] == "WHITELISTED":
        print(f"  {r['source']}.{r['table']}: {r.get('reason')} max={r.get('max_date')} stale={r.get('staleness_days')}")
