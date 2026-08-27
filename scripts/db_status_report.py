"""
数据库统一状态报告脚本。
分析所有 .db 文件，检查引用一致性。
"""

import re
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis")
BACKEND_ROOT = PROJECT_ROOT / "backend"


def find_all_dbs():
    """Find all .db files in project (excluding backup dirs)."""
    dbs = []
    for p in PROJECT_ROOT.rglob("*.db"):
        rel = p.relative_to(PROJECT_ROOT)
        parts = set(rel.parts)
        if parts & {".cleanup-backup", "__pycache__"}:
            continue
        dbs.append((rel, p.stat().st_size))
    return sorted(dbs, key=lambda x: str(x[0]))


def find_db_refs_in_code():
    """Find all .db file references in Python code."""
    refs = defaultdict(set)
    for pyfile in BACKEND_ROOT.rglob("*.py"):
        rel = pyfile.relative_to(BACKEND_ROOT)
        parts = set(rel.parts)
        if parts & {"library", "alembic", "__pycache__"}:
            continue
        try:
            with open(pyfile, encoding="utf-8") as f:
                content = f.read()
        except Exception:
            continue
        for m in re.finditer(r'["\']([^"\']+\.db)["\']', content):
            dbname = m.group(1)
            refs[dbname].add(str(rel))
    return refs


def main():
    print("=" * 60)
    print("数据库文件状态报告")
    print("=" * 60)

    dbs = find_all_dbs()
    refs = find_db_refs_in_code()

    # By directory
    by_dir = defaultdict(list)
    for rel, size in dbs:
        d = str(rel.parent)
        by_dir[d].append((rel.name, size))

    print(f"\n总数据库文件数: {len(dbs)}")
    print(f"总大小: {sum(s for _, s in dbs) / (1024 * 1024):.1f} MB\n")

    for d in sorted(by_dir):
        files = by_dir[d]
        total = sum(s for _, s in files)
        print(f"\n📁 {d}/ ({total / (1024 * 1024):.1f} MB)")
        for name, size in files:
            size_mb = size / (1024 * 1024)
            ref_count = len(refs.get(name, set()))
            status = "✅" if ref_count > 0 else "⚠️ (未引用)"
            print(f"  {status} {name} ({size_mb:.1f} MB) - {ref_count} 处引用")

    # Check for orphan refs (code references files that don't exist)
    existing = {r.name for r, _ in dbs}
    orphan_refs = {k: v for k, v in refs.items() if k not in existing}
    if orphan_refs:
        print("\n⚠️ 代码引用但文件不存在的数据库:")
        for name, files in orphan_refs.items():
            print(f"  {name}: {files}")

    # Check duplicate names across dirs
    name_dirs = defaultdict(list)
    for rel, _ in dbs:
        name_dirs[rel.name].append(str(rel.parent))
    dup_names = {k: v for k, v in name_dirs.items() if len(v) > 1}
    if dup_names:
        print("\n⚠️ 同名数据库在不同目录:")
        for name, dirs in dup_names.items():
            print(f"  {name}: {dirs}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
