import re

p = r"c:\Users\Scarcity\Desktop\Data-analysis\backend\src\apps\crawler\cattle_global\scripts\freshness_scan.py"
t = open(p, encoding="utf-8").read()

# CORE_TABLES block
i = t.find("CORE_TABLES")
core = t[i : t.find("WHITELIST", i)]
print("=== CORE_TABLES 中 grain_futures / farm_prices 归属 ===")
for m in re.finditer(r'"(grain_futures|farm_prices)"', core):
    # find enclosing source key: search backwards for 'SOURCE": ['
    seg = core[: m.start()]
    srcs = re.findall(r'"([a-z_0-9]+)": \[', seg)
    src = srcs[-1] if srcs else "?"
    print(f"  {m.group(1):20s} -> source={src}")

# also check grain_futures collector target db
print()
print("=== grain_futures_collector.py 头部 ===")
p2 = r"c:\Users\Scarcity\Desktop\Data-analysis\backend\src\apps\crawler\cattle_global\infrastructure\collectors\grain_futures_collector.py"
t2 = open(p2, encoding="utf-8").read()
print(t2[:2500])
