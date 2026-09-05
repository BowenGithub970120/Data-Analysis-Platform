"""提取当前无法获取/滞后的数据源与表清单。"""
import json
import subprocess
import sys

PY = r"C:\Users\Scarcity\.workbuddy\binaries\python\versions\3.13.12\python.exe"
SCAN = r"C:\Users\Scarcity\Desktop\Data-analysis\backend\src\apps\crawler\cattle_global\scripts\freshness_scan.py"

proc = subprocess.run(
    [PY, SCAN, "--no-baseline"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
    env={"PYTHONPATH": r"C:\Users\Scarcity\Desktop\Data-analysis"},
)
out = proc.stdout + proc.stderr
start = out.find("{")
end = out.rfind("}")
data = json.loads(out[start : end + 1])

print(f"=== 全局: total={data['total']} crit={data['crit']} warn={data['warn']} ok={data['ok']} whitelisted={data['whitelisted']} ===")
print()

print("### 源级白名单（整源冻结）")
for src, reason in data["whitelist"].items():
    print(f"- {src}: {reason[:120]}")

print()
print("### 表级白名单（WHITELISTED 状态）")
for t in data["tables"]:
    if t["status"] == "WHITELISTED":
        wr = t.get("whitelist_reason", "")
        print(f"- {t['source']}.{t['table']} | freq={t['frequency']} max={t['max_date']} 停滞={t['staleness_days']}天")
        print(f"    原因: {wr[:160]}")

print()
print("### WARN（滞后但未冻结）")
for t in data["tables"]:
    if t["status"] == "WARN":
        print(f"- {t['source']}.{t['table']} | freq={t['frequency']} max={t['max_date']} 滞后={t['staleness_days']}天")

print()
print("### CRIT（若有）")
for t in data["tables"]:
    if t["status"] == "CRIT":
        print(f"- {t['source']}.{t['table']} | max={t['max_date']} 滞后={t['staleness_days']}天")
