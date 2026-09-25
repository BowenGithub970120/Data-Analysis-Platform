"""扫描全仓 SQLite 数据库，生成联邦目录。

产出：data/db_catalog.json（提交入库，作为「有哪些库、多大、什么性质」的单一真相点）
用法：python backend/scripts/scan_db_catalog.py [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def classify(rel: str) -> tuple[str, str]:
    """返回 (data_class, owner_hint)。"""
    p = rel.replace("\\", "/")
    if "/.git/" in p or p.startswith("node_modules/"):
        return "excluded", ""
    if "/htmlcov/" in p or "/.pytest_cache/" in p:
        return "excluded", ""
    if "test" in p.lower():
        return "test", ""
    if p.startswith("data/app/"):
        return "app", "app"
    if p.startswith("data/crawler/"):
        return "crawler_raw", "crawler"
    if p.startswith("data/cattle_global/"):
        return "cattle_global", "cattle_global"
    if p.startswith("data/"):
        return "data_other", ""
    if "/cattle_global/" in p:
        return "cattle_global", "cattle_global"
    if "cache" in p.lower():
        return "cache", ""
    if p.startswith("backend/"):
        return "backend_local", ""
    return "unknown", ""


def probe(db: Path) -> dict:
    info = {
        "path": db.relative_to(REPO).as_posix(),
        "size_bytes": db.stat().st_size,
        "size_mb": round(db.stat().st_size / 1048576, 2),
        "mtime": datetime.fromtimestamp(db.stat().st_mtime).isoformat(timespec="seconds"),
        "tables": [],
        "table_count": 0,
        "row_total": 0,
        "error": None,
    }
    try:
        uri = f"file:{db.as_posix()}?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            rows = con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            names = [r[0] for r in rows]
            info["table_count"] = len(names)
            total = 0
            detail = []
            for n in names:
                try:
                    c = con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0]
                except sqlite3.Error:
                    c = -1
                total += max(c, 0)
                detail.append({"name": n, "rows": c})
            info["tables"] = detail
            info["row_total"] = total
        finally:
            con.close()
    except sqlite3.Error as e:  # 损坏 / 加密 / 被锁
        info["error"] = f"{type(e).__name__}: {e}"[:120]
    return info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "data" / "db_catalog.json"))
    args = ap.parse_args()

    dbs = []
    for dp, dn, fn in os.walk(REPO):
        # 与 db_layout_check.find_dbs 保持同一套排除规则，否则联邦目录会记录
        # 门禁认为"不存在"的库，造成规则 3 的 stale 误报。
        dn[:] = [
            d
            for d in dn
            if d
            not in (
                "node_modules",
                ".git",
                "__pycache__",
                "htmlcov",
                ".pytest_cache",
                # 备份目录：有意排除（ADR-046），备份不是业务库
                "backups",
                "_backups",
                "_tmp",
            )
        ]
        for f in fn:
            if f.endswith(".db") or f.endswith(".sqlite") or f.endswith(".sqlite3"):
                dbs.append(Path(dp) / f)

    t0 = time.time()
    entries = []
    for db in sorted(dbs):
        rel = db.relative_to(REPO).as_posix()
        dc, owner = classify(rel)
        if dc == "excluded":
            continue
        e = probe(db)
        e["data_class"] = dc
        e["owner_hint"] = owner
        entries.append(e)

    by_class: dict[str, list] = {}
    for e in entries:
        by_class.setdefault(e["data_class"], []).append(e)

    catalog = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "repo_root": str(REPO),
        "scan_seconds": round(time.time() - t0, 1),
        "totals": {
            "db_count": len(entries),
            "size_bytes": sum(e["size_bytes"] for e in entries),
            "size_gb": round(sum(e["size_bytes"] for e in entries) / 1073741824, 2),
            "table_count": sum(e["table_count"] for e in entries),
            "row_total": sum(e["row_total"] for e in entries),
        },
        "by_class": {
            k: {
                "count": len(v),
                "size_mb": round(sum(x["size_bytes"] for x in v) / 1048576, 2),
                "dbs": [x["path"] for x in v],
            }
            for k, v in sorted(by_class.items())
        },
        "databases": entries,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")

    t = catalog["totals"]
    print(f"扫描 {t['db_count']} 个库 / {t['size_gb']} GB / {t['table_count']} 张表 / {t['row_total']} 行")
    print(f"耗时 {catalog['scan_seconds']}s → {out}")
    print()
    print("=== 按 data_class 分布 ===")
    for k, v in catalog["by_class"].items():
        print(f"  {k:16s} count={v['count']:3d}  size={v['size_mb']:9.2f} MB")
    bad = [e for e in entries if e["error"]]
    if bad:
        print()
        print("=== 无法打开（损坏/被锁）===")
        for e in bad:
            print(f"  {e['path']}: {e['error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
