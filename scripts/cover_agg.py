import json
from collections import defaultdict

with open("coverage.json") as f:
    data = json.load(f)
files = data["files"]
total = data["totals"]
print("=== TOTALS ===")
print(f"Covered: {total['covered_lines']} / {total['num_statements']} = {total['percent_covered']:.1f}%")
print(f"Files: {len(files)}")
print()

# Group by top-level dir under backend
by_dir = defaultdict(list)
for path, info in files.items():
    if info["summary"]["num_statements"] > 0:
        norm = path.replace("\\", "/")
        parts = norm.split("/")
        if len(parts) >= 2 and parts[0] == "backend":
            top = parts[1]
        else:
            top = parts[0]
        by_dir[top].append(
            (
                path,
                info["summary"]["percent_covered"],
                info["summary"]["num_statements"],
                info["summary"]["covered_lines"],
            )
        )

print("=== AGGREGATE BY DIRECTORY (sorted by coverage %) ===")
dir_stats = []
for d, items in by_dir.items():
    total_stmts = sum(s[2] for s in items)
    covered = sum(s[3] for s in items)
    pct = covered / total_stmts * 100 if total_stmts else 0
    dir_stats.append((d, pct, total_stmts, covered, len(items)))
for d, pct, stmts, cov, n in sorted(dir_stats, key=lambda x: x[1]):
    print(f"  {d:35s} {cov:6d}/{stmts:6d} ({pct:5.1f}%) - {n} files")

print()
print("=== FILES < 50% COVERAGE (top 40 by absolute uncovered lines) ===")
low_files = []
for path, info in files.items():
    s = info["summary"]
    if s["num_statements"] > 5 and s["percent_covered"] < 50:
        low_files.append(
            (
                path,
                s["percent_covered"],
                s["num_statements"],
                s["covered_lines"],
                s["num_statements"] - s["covered_lines"],
            )
        )
for path, pct, stmts, cov, miss in sorted(low_files, key=lambda x: -x[4])[:40]:
    print(f"  {path:80s} {cov:4d}/{stmts:4d} ({pct:5.1f}%)  miss={miss}")

print()
print("=== FILES 0% COVERAGE (any size) ===")
zero = [
    (p, i["summary"]["num_statements"])
    for p, i in files.items()
    if i["summary"]["num_statements"] > 0 and i["summary"]["percent_covered"] == 0
]
for p, n in sorted(zero, key=lambda x: -x[1])[:30]:
    print(f"  {p:80s} stmts={n}")

print()
print(f"=== {len(low_files)} total files with <50% coverage ===")
print(
    f"=== {len([f for f, i in files.items() if i['summary']['num_statements'] > 0 and i['summary']['percent_covered'] == 0])} total files with 0% coverage ==="
)
