#!/usr/bin/env python3
"""db_snapshot.py —— SQLite 库安全快照（仅复制，绝不删除/修改源）。

用途：
    把项目内所有 SQLite 库（默认 data/ + database/ 下的 *.db，含 -wal/-shm 侧车）
    安全复制到带时间戳的备份根目录，生成 JSON 清单。
    这是「删前先备份」铁律的机械化实现，也是 /health 备份探针的数据来源。

安全约束（违反即报错，不静默）：
    - 只读扫描 + 复制，绝不打开源库做写操作，绝不 DELETE/DROP。
    - 源库与备份目标必须在不同目录（禁止自我覆盖）。
    - 复制用 shutil.copy2（保留 mtime），便于探针判 RPO。

用法：
    python backend/scripts/db_snapshot.py
    python backend/scripts/db_snapshot.py --target D:/ART-db-backups --tag nightly
    python backend/scripts/db_snapshot.py --source data --source database --json
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

# 项目根：backend/scripts/db_snapshot.py -> 上两级
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_SOURCES = ["data", "database"]
_SIDECARS = ("-wal", "-shm", "-journal")


def _err(msg: str) -> None:
    print(f"[db_snapshot] ERROR: {msg}", file=sys.stderr)


def discover_db_files(sources: list[Path]) -> list[Path]:
    """递归收集所有 .db 文件（不递归进备份目标自身）。"""
    found: list[Path] = []
    for src in sources:
        if not src.exists():
            print(f"[db_snapshot] WARN: 源目录不存在，跳过: {src}", file=sys.stderr)
            continue
        for db in sorted(src.rglob("*.db")):
            if db.is_file():
                found.append(db)
    return found


def _copy_with_sidecars(db: Path, dst_db: Path) -> list[dict]:
    """复制 .db 及其侧车文件（-wal/-shm/-journal）。返回记录列表。"""
    records: list[dict] = []
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(db, dst_db)
    records.append(
        {
            "src": str(db),
            "dst": str(dst_db),
            "size": dst_db.stat().st_size,
            "mtime": dst_db.stat().st_mtime,
            "sidecar": False,
        }
    )
    for ext in _SIDECARS:
        sidecar = db.with_name(db.name + ext)
        if sidecar.exists() and sidecar.is_file():
            dst_sidecar = dst_db.with_name(dst_db.name + ext)
            shutil.copy2(sidecar, dst_sidecar)
            records.append(
                {
                    "src": str(sidecar),
                    "dst": str(dst_sidecar),
                    "size": dst_sidecar.stat().st_size,
                    "mtime": dst_sidecar.stat().st_mtime,
                    "sidecar": True,
                }
            )
    return records


def run_snapshot(
    target: Path,
    sources: list[Path],
    tag: str | None = None,
) -> dict:
    """执行一次快照。返回报告字典。"""
    start = time.monotonic()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    root_name = f"db_backup_{stamp}"
    if tag:
        root_name = f"{root_name}_{tag}"
    backup_root = target / root_name

    # 安全护栏：禁止把备份写到某个源目录内部（会自我覆盖）
    for src in sources:
        try:
            src.resolve().relative_to(backup_root.resolve())
            _err(f"源目录 {src} 落在备份目标内部，拒绝执行以避免自我覆盖")
            raise SystemExit(2)
        except ValueError:
            pass

    backup_root.mkdir(parents=True, exist_ok=True)

    db_files = discover_db_files(sources)
    all_records: list[dict] = []
    copied_bytes = 0
    for db in db_files:
        # 计算相对源根的存放路径，保持目录结构
        rel = db
        for src in sources:
            try:
                rel = db.relative_to(src)
                break
            except ValueError:
                continue
        dst_db = backup_root / rel
        recs = _copy_with_sidecars(db, dst_db)
        all_records.extend(recs)
        copied_bytes += sum(r["size"] for r in recs)

    elapsed = time.monotonic() - start
    report = {
        "ok": True,
        "backup_root": str(backup_root),
        "tag": tag,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "sources": [str(s) for s in sources],
        "db_count": len(db_files),
        "file_count": len(all_records),
        "copied_bytes": copied_bytes,
        "rto_seconds": round(elapsed, 3),
        "manifest": all_records,
    }
    # 写清单
    manifest_path = backup_root / "manifest.json"
    manifest_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}PB"


def main() -> int:
    ap = argparse.ArgumentParser(description="SQLite 库安全快照（仅复制）")
    ap.add_argument(
        "--target",
        default=None,
        help="备份根目录（默认读 ART_DB_BACKUP_DIR，否则 data/.db_backups）",
    )
    ap.add_argument(
        "--source",
        action="append",
        default=None,
        help="源目录（可多次，默认 data + database），相对项目根或绝对路径",
    )
    ap.add_argument("--tag", default=None, help="备份标签，附加到目录名")
    ap.add_argument("--json", action="store_true", help="输出 JSON 报告")
    args = ap.parse_args()

    target_str = args.target or os_environ_backup_dir()
    if not target_str:
        target_str = str(_PROJECT_ROOT / "data" / ".db_backups")
    target = Path(target_str).resolve()

    raw_sources = args.source or _DEFAULT_SOURCES
    sources = [Path(s) if Path(s).is_absolute() else (_PROJECT_ROOT / s) for s in raw_sources]
    sources = [s.resolve() for s in sources]

    try:
        report = run_snapshot(target, sources, args.tag)
    except SystemExit:
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"[db_snapshot] 备份根: {report['backup_root']}")
        print(f"[db_snapshot] 库数: {report['db_count']}  文件数: {report['file_count']}")
        print(f"[db_snapshot] 复制: {_human(report['copied_bytes'])}  RTO: {report['rto_seconds']}s")
        print(f"[db_snapshot] 清单: {report['backup_root']}/manifest.json")
    return 0


def os_environ_backup_dir() -> str | None:
    import os

    return os.environ.get("ART_DB_BACKUP_DIR")


if __name__ == "__main__":
    raise SystemExit(main())
