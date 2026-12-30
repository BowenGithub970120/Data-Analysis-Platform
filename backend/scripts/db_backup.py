#!/usr/bin/env python3
"""DB 备份 —— SQLite 唯一真相源的离盘一致快照（2026-12-30 重建）。

为什么重建这个脚本
------------------
``scripts/backup_sqlite.py`` 与 ``backend/scripts/db_snapshot.py`` 都于 2026-10-25
（commit dced6cc1「archive backup mechanisms」）随「备份机制归档」一并移出版本库，
但四个引用面仍原地指向它们，于是备份链条整体失效：

  1. ``docker-compose.yml`` 的 db-backup 每日 03:00 cron 调 ``scripts/backup_sqlite.py``
  2. ``docs/NEXT.md`` 记载的 ART-DBBackup 计划任务调同一脚本
  3. ``backend/scripts/weekly_check.py`` 读备份目录算「备份新鲜度」
  4. ``backend/src/apps/system/infrastructure/backup_probe.py`` 给 ``/health`` 的
     ``backup`` 字段供数（当前恒为 unknown）

2026-12-30 实测：``~/Desktop/ART-db-backups``、OneDrive 副本、``data/.db_backups``
三个目录**全部不存在**，系统里没有任何备份产物。而备份是本项目唯一的兜底
（无 CI 兜底、DB 改动不可回滚、``git`` 不入库 ``.db``），故必须有一个能跑的脚本。

口径（沿用既有约定，不新造）
--------------------------
* 备份根：``$ART_DB_BACKUP_DIR``，默认 ``~/Desktop/ART-db-backups``
  —— 与 ``backend/scripts/weekly_check.py:36``、
  ``backend/src/apps/system/infrastructure/backup_probe.py:23`` 同源，
  改了这里必须同步改那两处，否则「备份新鲜度」永远报缺失。
* 备份范围：``data/`` 下的**活库**（2026-12-30 实测 42 个 / 3.8 GB）；
  ``database/`` 目录当前已无 ``.db``（NEXT.md:678 的「41 个备份副本」口径已过时），
  仍作为可选根保留，若将来重新出现副本会一并快照并在输出中标注。
* 排除：``backups`` / ``_backups`` / ``.db_backups``（与
  ``backend/scripts/db_layout_check.py:69`` 的 BACKUP_DIRS 同集）、``_tmp``
  及常见工具目录 —— 备份产物本身不得再被当成活库备份。
* 快照方式：``sqlite3.Connection.backup()`` 整库一致快照（ADR-052 执行结果章节
  已实证该路径：44 条回滚 SQL + 副本回滚演练 5/5 PASS）。**源库以只读模式打开，
  本脚本不写生产库任何字节。**

用法
----
    python backend/scripts/db_backup.py                  # 全量快照（默认等价 --all）
    python backend/scripts/db_backup.py --all --tag pre-change
    python backend/scripts/db_backup.py --dry-run        # 只列计划，不落盘
    python backend/scripts/db_backup.py --verify         # 校验最近一次快照可读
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
BACKUP_ROOT = Path(os.environ.get("ART_DB_BACKUP_DIR") or (Path.home() / "Desktop" / "ART-db-backups"))
SOURCE_ROOTS = (REPO / "data", REPO / "database")
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "htmlcov", ".pytest_cache"}
BACKUP_DIRS = {"backups", "_backups", ".db_backups"}
TMP_DIRS = {"_tmp"}
MANIFEST_NAME = "manifest.json"


def _force_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def iter_live_dbs() -> list[Path]:
    """列出需要快照的活库（已排除备份产物目录与临时目录）。"""
    found: list[Path] = []
    for root in SOURCE_ROOTS:
        if not root.is_dir():
            continue
        for path in root.rglob("*.db"):
            rel_parts = path.relative_to(root).parts
            if any(part in SKIP_DIRS or part in BACKUP_DIRS or part in TMP_DIRS for part in rel_parts):
                continue
            try:
                if path.stat().st_size == 0:
                    continue
            except OSError:
                continue
            found.append(path)
    return sorted(found)


def snapshot(src: Path, dst: Path) -> tuple[int, float]:
    """整库一致快照。返回（目标字节数, 耗时秒）。源库只读打开。"""
    start = time.perf_counter()
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True)
    try:
        dst_conn = sqlite3.connect(dst)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
    finally:
        src_conn.close()
    return dst.stat().st_size, time.perf_counter() - start


def verify_db(path: Path) -> tuple[bool, str]:
    """只读校验快照：能否打开 + integrity_check + 表数。"""
    try:
        conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        return False, f"open_failed: {exc}"
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
        if not row or str(row[0]).lower() != "ok":
            return False, f"integrity: {row}"
        tables = conn.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()
        return True, f"tables={int(tables[0]) if tables else 0}"
    except sqlite3.Error as exc:
        return False, f"read_failed: {exc}"
    finally:
        conn.close()


def newest_snapshot_dir() -> Path | None:
    if not BACKUP_ROOT.is_dir():
        return None
    dirs = sorted((p for p in BACKUP_ROOT.iterdir() if p.is_dir()), key=lambda p: p.name)
    return dirs[-1] if dirs else None


def run_verify() -> int:
    target = newest_snapshot_dir()
    if target is None:
        print(f"[verify] 备份根下没有任何快照目录：{BACKUP_ROOT}")
        return 1
    manifest_path = target / MANIFEST_NAME
    print(f"[verify] 快照目录：{target}")
    if not manifest_path.is_file():
        print("[verify] 缺少 manifest.json，无法确认这次快照的库清单")
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("entries", [])
    failed = 0
    for entry in entries:
        snap = target / entry["snapshot"]
        ok, detail = verify_db(snap)
        if not ok:
            failed += 1
            print(f"  ✗ {entry['source']} → {detail}")
        else:
            print(f"  ✓ {entry['source']}  {detail}")
    print(f"[verify] 合计 {len(entries)} 库，失败 {failed}")
    return 1 if failed else 0


def run_backup(tag: str, dry_run: bool) -> int:
    dbs = iter_live_dbs()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    tag_dir = BACKUP_ROOT / f"db_backup_{tag}_{stamp}"
    print(f"[backup] 备份根：{BACKUP_ROOT}")
    print(f"[backup] 目标目录：{tag_dir}")
    print(f"[backup] 活库数量：{len(dbs)}")
    if dry_run:
        for path in dbs:
            size = path.stat().st_size
            print(f"  · {path.relative_to(REPO)}  {size / 1048576:.1f} MB")
        total = sum(p.stat().st_size for p in dbs)
        print(f"[backup][dry-run] 计划总字节 {total / 1048576:.1f} MB，未落盘")
        return 0
    if not dbs:
        print("[backup] 没有找到任何活库，未执行快照")
        return 1
    entries: list[dict] = []
    failures: list[str] = []
    started = time.perf_counter()
    for path in dbs:
        rel = path.relative_to(REPO)
        dst = tag_dir / rel
        try:
            size, elapsed = snapshot(path, dst)
        except (sqlite3.Error, OSError) as exc:
            failures.append(f"{rel}: {exc}")
            print(f"  ✗ {rel}  {exc}")
            continue
        entries.append(
            {
                "source": rel.as_posix(),
                "snapshot": dst.relative_to(tag_dir).as_posix(),
                "bytes": size,
                "seconds": round(elapsed, 3),
            }
        )
        print(f"  ✓ {rel}  {size / 1048576:.1f} MB  {elapsed:.2f}s")
    total_seconds = time.perf_counter() - started
    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "tag": tag,
        "repo": str(REPO),
        "db_count": len(entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "total_seconds": round(total_seconds, 2),
        "failures": failures,
        "entries": entries,
    }
    tag_dir.mkdir(parents=True, exist_ok=True)
    (tag_dir / MANIFEST_NAME).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[backup] 完成：{len(entries)} 库 / {manifest['total_bytes'] / 1048576:.1f} MB / {total_seconds:.2f}s")
    print(f"[backup] manifest：{tag_dir / MANIFEST_NAME}")
    if failures:
        print(f"[backup] 失败 {len(failures)} 库：")
        for line in failures:
            print(f"  - {line}")
        return 1
    return 0


def main() -> int:
    _force_utf8_console()
    parser = argparse.ArgumentParser(description="DB 离盘一致快照（备份唯一兜底）")
    parser.add_argument("--all", action="store_true", help="全量快照（默认行为）")
    parser.add_argument("--tag", default="auto", help="快照标签，默认 auto")
    parser.add_argument("--dry-run", action="store_true", help="只列计划，不落盘")
    parser.add_argument("--verify", action="store_true", help="校验最近一次快照可读")
    args = parser.parse_args()
    if args.verify:
        return run_verify()
    return run_backup(args.tag, args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
