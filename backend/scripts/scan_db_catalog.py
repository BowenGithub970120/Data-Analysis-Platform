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


# --- Phase 2 (ADR-047) 扩展：owner / 温冷 / 读写模式 -------------------------
APPS_DIR = REPO / "backend" / "src" / "apps"
APPS = {y.parent.name for y in APPS_DIR.glob("*/app.yaml")}

# 跨域库归属显式纠偏表（启发式不够时在这里补）
_EXPLICIT_OWNER = {
    "cattle_global_jobs.db": "cattle_global",
    "scheduler.db": "scheduler",
}


def resolve_owner(rel: str, data_class: str, stem: str) -> str:
    """把库路径解析到 owner app / 域。启发式，可经 app 配置显式回填。"""
    if stem in _EXPLICIT_OWNER:
        return _EXPLICIT_OWNER[stem]
    if data_class == "app":
        return stem if stem in APPS else "platform"
    if data_class in ("cattle_global", "crawler_raw", "data_other"):
        return data_class
    return data_class or "unknown"


def derive_temperature(mtime_iso: str, size_mb: float, stem: str) -> str:
    """hot=近7天改或>200MB或热点名；warm=近30天改或>50MB；cold=其余。"""
    try:
        mt = datetime.fromisoformat(mtime_iso)
        age_days = (datetime.now() - mt).days
    except Exception:
        age_days = 9999
    hot_names = {
        "cattle_global",
        "market_prices",
        "market_insight",
        "unified",
        "logs",
        "market_data",
    }
    if age_days <= 7 or size_mb >= 200 or stem in hot_names:
        return "hot"
    if age_days <= 30 or size_mb >= 50:
        return "warm"
    return "cold"


def derive_rw_mode(rel: str) -> str:
    return "ro" if "cache" in rel.lower() else "rw"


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
                # 2026-10-11 增补：db_snapshot.py 未显式传 --target 时的**默认**备份根。
                # 与 db_layout_check.py 的 BACKUP_DIRS 必须同步维护（同一缺陷的两处副本），
                # 否则跑完备份再扫描会把 42 个备份库当成业务库写进联邦目录。
                ".db_backups",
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
        e["owner_app"] = resolve_owner(rel, dc, db.stem)
        e["temperature"] = derive_temperature(e["mtime"], e["size_mb"], db.stem)
        e["rw_mode"] = derive_rw_mode(rel)
        entries.append(e)

    by_class: dict[str, list] = {}
    for e in entries:
        by_class.setdefault(e["data_class"], []).append(e)

    by_temperature: dict[str, int] = {}
    for e in entries:
        by_temperature[e["temperature"]] = by_temperature.get(e["temperature"], 0) + 1

    catalog = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "repo_root": str(REPO),
        "scan_seconds": round(time.time() - t0, 1),
        "notes": {
            "live_vs_backup": "本目录仅含活库；$ART_DB_BACKUP_DIR（默认 ~/Desktop/ART-db-backups，2026-10-19 已迁出仓库）与 deliverables/gstack/_backups/** 为备份副本，由备份机制单独管理，不计入此处（故实际活库约 41-43 个，而非全仓 85 个含副本）。",
            "owner_app": "启发式：data/app/<app>.db 归属同名 app，其余归 platform/cattle_global/crawler/scheduler 域；精确归属可在 app 配置中显式声明后回填 _EXPLICIT_OWNER。",
            "temperature": "hot=近7天改或>200MB或热点名；warm=近30天改或>50MB；cold=其余。",
            "rw_mode": "rw=默认单写者可写；ro=缓存类。写并发由连接模型单写者纪律保证（ADR-034/048）。",
        },
        "by_temperature": by_temperature,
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
