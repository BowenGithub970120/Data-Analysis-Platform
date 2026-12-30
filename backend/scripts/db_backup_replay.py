#!/usr/bin/env python3
"""备份回放演练 —— ADR-050「备份回放演练」的落地脚本（2026-12-31）。

为什么需要它：ADR-050:17 要求「定期从备份还原到隔离环境，验证 RTO/RPO；记录实测值」，
并把它定为「可逆性」的硬证据。而本项目此前 0 个备份产物（脚本随 db_snapshot 于
2026-10-25 归档出仓，cron 调的是不存在的文件），「备份是唯一兜底」缺少实证。
``backend/scripts/db_backup.py`` 重建了备份能力，本脚本补上另一半：把快照真正还原回来。

    python backend/scripts/db_backup_replay.py              # 演练（最大/中位/最小各 1 个库）
    python backend/scripts/db_backup_replay.py --db iam.db  # 指定库
    python backend/scripts/db_backup_replay.py --no-log     # 不写 docs/health-log.md
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKUP_ROOT = Path(os.environ.get("ART_DB_BACKUP_DIR") or (Path.home() / "Desktop" / "ART-db-backups"))
HEALTH_LOG = REPO / "docs" / "health-log.md"


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def latest_snapshot() -> Path | None:
    if not BACKUP_ROOT.is_dir():
        return None
    dirs = sorted(
        (p for p in BACKUP_ROOT.iterdir() if p.is_dir() and p.name.startswith("db_backup_")), key=lambda p: p.name
    )
    return dirs[-1] if dirs else None


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    out: dict[str, int] = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        try:
            out[name] = int(conn.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0])
        except sqlite3.Error:
            out[name] = -1
    return out


def verify(path: Path) -> tuple[bool, dict[str, int]]:
    try:
        conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return False, {}
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
        if not row or str(row[0]).lower() != "ok":
            return False, {}
        return True, table_counts(conn)
    except sqlite3.Error:
        return False, {}
    finally:
        conn.close()


def main() -> int:
    _utf8_console()
    parser = argparse.ArgumentParser(description="备份回放演练（RTO/RPO 实测）")
    parser.add_argument("--db", action="append", default=[], help="指定演练库名（可重复）")
    parser.add_argument("--no-log", action="store_true", help="不写 docs/health-log.md")
    args = parser.parse_args()

    snapshot = latest_snapshot()
    if snapshot is None:
        print(f"[replay] 备份根下没有快照：{BACKUP_ROOT}（先跑 backend/scripts/db_backup.py --all）")
        return 1
    manifest_path = snapshot / "manifest.json"
    if not manifest_path.is_file():
        print(f"[replay] 快照缺 manifest.json：{snapshot}")
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("entries", [])
    created_at = manifest.get("created_at", "")
    print(f"[replay] 快照：{snapshot}（{created_at}）")

    if args.db:
        names = set(args.db)
        targets = [e["source"] for e in entries if Path(e["source"]).name in names]
    elif entries:
        ordered = sorted(entries, key=lambda e: e.get("bytes", 0))
        targets = list(
            dict.fromkeys([ordered[0]["source"], ordered[len(ordered) // 2]["source"], ordered[-1]["source"]])
        )
    else:
        targets = []
    if not targets:
        print("[replay] 没有可演练的库")
        return 1

    restore_root = Path(tempfile.mkdtemp(prefix="art_replay_"))
    print(f"[replay] 还原目标（隔离）：{restore_root}")
    rows: list[str] = []
    failed = 0
    for source in targets:
        snap_file = snapshot / source
        if not snap_file.is_file():
            print(f"  ✗ {source} 快照缺失")
            failed += 1
            continue
        started = time.perf_counter()
        dst = restore_root / Path(source).name
        shutil.copy2(snap_file, dst)
        rto = time.perf_counter() - started
        ok, snap_tables = verify(dst)
        live_file = REPO / source
        live_ok, live_tables = (False, {})
        if live_file.is_file():
            live_ok, live_tables = verify(live_file)
        match = bool(snap_tables) and snap_tables == live_tables
        if not ok:
            failed += 1
        print(
            f"  {'✓' if ok else '✗'} {source}  还原 {rto:.2f}s  integrity={'ok' if ok else 'fail'}  "
            f"表数={len(snap_tables)}  行数比对={'一致' if match else '不一致'}"
        )
        rows.append(
            f"| `{source}` | {rto:.2f} | {'ok' if ok else 'fail'} | {len(snap_tables)} | {'一致' if match else '不一致'} |"
        )

    age = None
    if created_at:
        try:
            age = round((datetime.now() - datetime.fromisoformat(created_at)).total_seconds() / 3600, 2)
        except ValueError:
            age = None
    print(f"[replay] RPO（快照距今）：{age} 小时" if age is not None else "[replay] RPO：无法计算")

    if not args.no_log:
        block = [
            "",
            f"## {datetime.now().strftime('%Y-%m-%d %H:%M')} 备份回放演练",
            "",
            f"- 快照目录：`{snapshot}`",
            f"- 快照时刻：{created_at}",
            f"- RPO（快照距今）：{age} 小时" if age is not None else "- RPO：无法计算",
            "",
            "| 库 | 还原耗时(s) | 完整性 | 表数 | 行数比对 |",
            "| --- | --- | --- | --- | --- |",
            *rows,
            "",
        ]
        HEALTH_LOG.parent.mkdir(parents=True, exist_ok=True)
        with HEALTH_LOG.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(block) + "\n")
        print(f"[replay] 报告已追加：{HEALTH_LOG}")
    print(f"[replay] 还原目录保留在 {restore_root}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
