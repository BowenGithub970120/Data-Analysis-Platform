import re
from collections import Counter

path = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\freshness_scan_daily.log"
b = open(path, "rb").read()

dec = b[1567:].decode("utf-16-le", errors="replace")

rec = re.compile(
    r'"source"\s*:\s*"([^"]+)"\s*,\s*'
    r'"table"\s*:\s*"([^"]+)"\s*,\s*'
    r'"frequency"\s*:\s*"([^"]+)"\s*,\s*'
    r'"max_date"\s*:\s*"([^"]*)"\s*,\s*'
    r'"row_count"\s*:\s*(\d+)\s*,\s*'
    r'"staleness_days"\s*:\s*(\d+)\s*,\s*'
    r'"status"\s*:\s*"([^"]+)"\s*,\s*'
    r'"reason"\s*:\s*"([^"]+)"'
)
matches = rec.findall(dec)
print("=== 解析到表记录数:", len(matches))

sc = Counter(m[6] for m in matches)
print("=== 状态分布 ===", dict(sc))

print("\n=== 非 OK 表（按超期天数降序）===")
non_ok = [m for m in matches if m[6] != "OK"]
for m in sorted(non_ok, key=lambda x: -int(x[5])):
    print(f"  {m[6]:8s} max={m[3]:12s} stale={m[5]:>4s}d  {m[7]:8s} {m[0]:22s} {m[1]}")

print("\n=== OK 表数:", sum(1 for m in matches if m[6] == "OK"), " 非OK表数:", len(non_ok))

by_src = Counter((m[0], (m[6] != "OK")) for m in matches)
print("\n=== source → (总表数, 异常表数) ===")
for src in sorted(set(m[0] for m in matches)):
    tot = sum(1 for m in matches if m[0] == src)
    bad = sum(1 for m in matches if m[0] == src and m[6] != "OK")
    print(f"  {src:22s} total={tot:3d} bad={bad:3d}")
