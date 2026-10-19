#!/usr/bin/env python3
"""恢复演练脚本（A06）—— 每季度必做一次，且必须留记录。

为什么要有这个脚本：
    备份最大的失败模式不是"备份没跑"，而是"以为有备份、从没验证过能恢复回来"。
    本项目此前正是这个状态：3.17 GB / 48 个库，唯一有自动备份的只有 logs.db，
    并且**从来没有做过恢复演练**。备份没有演练等于没有备份。

这个脚本做什么（全程只读，不碰生产库）：
    1. 找到指定库的最新一份备份
    2. 复制到系统临时目录（不覆盖任何生产文件）
    3. PRAGMA integrity_check
    4. 逐表比对行数：备份 vs 生产库
    5. 把结果写入 docs/runbook/restore-drill-YYYY-MM-DD.md（带日期/耗时/行数）

用法：
    python scripts/restore_drill.py                 # 默认演练 logs.db
    python scripts/restore_drill.py --db cattle_usa cattle_uruguay
    python scripts/restore_drill.py --all           # 全部 48 个库（较慢，约几分钟）
    python scripts/restore_drill.py --list          # 只列出可演练的库
"""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = PROJECT_ROOT / "data"
# 备份根（2026-10-19 迁出仓库）：与 scripts/backup_sqlite.py 读同一个环境变量，
# 避免「写备份」与「恢复演练」两端指向不同目录 —— 那会让演练永远报「无备份可演」，
# 灾备命脉静默失效（比演练失败更危险）。
BACKUP_ROOT = Path(os.environ.get("ART_DB_BACKUP_DIR") or (Path.home() / "Desktop" / "ART-db-backups"))
RUNBOOK_DIR = PROJECT_ROOT / "docs" / "runbook"

SCAN_EXCLUDE_DIRS = {"_tmp", "_backups", "backups", "cache", "training_locks"}


def _force_utf8_console() -> None:
    """Windows GBK 控制台下 print 中文/emoji 会抛 UnicodeEncodeError。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def discover_databases() -> list[Path]:
    return sorted(p for p in DATA_ROOT.rglob("*.db") if not any(part in SCAN_EXCLUDE_DIRS for part in p.parts))


def find_latest_backup(db_path: Path) -> Path | None:
    """在 $ART_DB_BACKUP_DIR/<源子目录>/<stem>/ 下找该库的最新一份备份。

    ⚠️ 必须带上源子目录：本项目存在同名库（data/app/unified.db 有 62 张表，
    data/cattle_global/unified.db 是 0 张表的空库；cattle_fao.db 亦有两份）。
    只按 stem 全局匹配会把空库备份判给有数据的库 —— 本脚本第一次跑就是这个假阳性。
    """
    stem = db_path.stem
    parent = db_path.parent.name
    candidates = sorted((BACKUP_ROOT / parent / stem).glob(f"{stem}_*.db"), key=lambda p: p.stat().st_mtime)
    return candidates[-1] if candidates else None


def table_row_counts(db_file: Path) -> dict[str, int]:
    """只读打开，返回 {表名: 行数}。"""
    uri = f"file:{db_file.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    try:
        names = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        counts = {}
        for name in names:
            try:
                counts[name] = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            except sqlite3.Error:
                counts[name] = -1  # 表存在但读不了（损坏征兆）
        return counts
    finally:
        conn.close()


def integrity_check(db_file: Path) -> str:
    uri = f"file:{db_file.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    try:
        return conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        conn.close()


def _display_path(path: Path) -> str:
    """路径转报告可读形式。

    2026-10-19：备份迁出仓库后，原 `backup.relative_to(PROJECT_ROOT)` 在备份位于
    仓库外时抛 ValueError —— 演练**找到了备份却在报告阶段崩掉**，
    等于灾备命脉在最需要它的时刻（真实演练）失效。
    改为：仓库内转相对路径（报告更短），仓库外保留绝对路径。
    """
    try:
        return path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def drill_one(db_path: Path) -> dict:
    started = time.perf_counter()
    backup = find_latest_backup(db_path)
    if backup is None:
        return {"db": db_path.name, "ok": False, "reason": "未找到任何备份文件"}

    tmp_dir = Path(tempfile.mkdtemp(prefix="restore_drill_"))
    restored = tmp_dir / db_path.name
    try:
        shutil.copy2(backup, restored)

        integrity = integrity_check(restored)
        src_counts = table_row_counts(db_path)
        bkp_counts = table_row_counts(restored)

        missing = sorted(set(src_counts) - set(bkp_counts))
        mismatched = {
            t: (src_counts[t], bkp_counts[t])
            for t in set(src_counts) & set(bkp_counts)
            if src_counts[t] != bkp_counts[t]
        }
        ok = integrity == "ok" and not missing and not mismatched
        elapsed = time.perf_counter() - started
        return {
            "db": db_path.name,
            "ok": ok,
            "backup": _display_path(backup),
            "backup_size_mb": backup.stat().st_size / 1048576,
            "backup_mtime": datetime.fromtimestamp(backup.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            "integrity": integrity,
            "tables": len(src_counts),
            "rows_src": sum(v for v in src_counts.values() if v > 0),
            "rows_bkp": sum(v for v in bkp_counts.values() if v > 0),
            "missing_tables": missing,
            "mismatched": mismatched,
            "seconds": round(elapsed, 2),
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def write_record(results: list[dict]) -> Path:
    RUNBOOK_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    path = RUNBOOK_DIR / f"restore-drill-{today}.md"
    ok_n = sum(1 for r in results if r.get("ok"))

    lines = [
        f"# 恢复演练记录 {today}",
        "",
        f"- 演练时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 演练库数：{len(results)}（通过 {ok_n} / 失败 {len(results) - ok_n}）",
        "- 命令：`python scripts/restore_drill.py --all`",
        "- 方法：备份文件 → 复制到临时目录 → `PRAGMA integrity_check` → 逐表比对行数。**全程只读，未覆盖任何生产库。**",
        "",
        "| 库 | 结果 | 备份文件 | 备份时间 | 体积 MB | integrity | 表数 | 源行数 | 备份行数 | 耗时 s |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if not r.get("ok") and "reason" in r:
            lines.append(f"| {r['db']} | ❌ | — | — | — | {r['reason']} | — | — | — | — |")
            continue
        lines.append(
            f"| {r['db']} | {'✅' if r['ok'] else '❌'} | `{r['backup']}` | {r['backup_mtime']} | "
            f"{r['backup_size_mb']:.1f} | {r['integrity']} | {r['tables']} | {r['rows_src']} | "
            f"{r['rows_bkp']} | {r['seconds']} |"
        )
        if r["missing_tables"]:
            lines.append(f"  - ⚠️ 缺失表：{', '.join(r['missing_tables'])}")
        if r["mismatched"]:
            lines.append(f"  - ⚠️ 行数不一致（源→备份）：{r['mismatched']}")

    lines += [
        "",
        "## 结论",
        "",
        "✅ 全部通过：备份可恢复，本次演练结束。" if ok_n == len(results) else "❌ 存在失败项，需排查后再依赖该备份。",
        "",
        "> 下次演练：本记录日期 + 3 个月。",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> int:
    _force_utf8_console()
    ap = argparse.ArgumentParser(description="SQLite 恢复演练（只读，不覆盖生产库）")
    ap.add_argument("--db", nargs="*", help="库名（stem），如 logs unified cattle_usa")
    ap.add_argument("--all", action="store_true", help="演练全部库")
    ap.add_argument("--list", action="store_true", help="只列出可演练的库")
    args = ap.parse_args()

    dbs = discover_databases()
    if args.list:
        for p in dbs:
            b = find_latest_backup(p)
            print(
                f"{p.relative_to(DATA_ROOT).as_posix():45s} "
                f"{p.stat().st_size / 1048576:8.1f} MB  最新备份: "
                f"{b.name if b else '❌ 无'}"
            )
        return 0

    if args.all:
        targets = dbs
    elif args.db:
        targets = [p for p in dbs if p.stem in set(args.db)]
        not_found = set(args.db) - {p.stem for p in targets}
        if not_found:
            print(f"⚠️ 未找到: {', '.join(sorted(not_found))}")
    else:
        targets = [p for p in dbs if p.stem == "logs"] or dbs[:1]

    print(f"开始恢复演练，共 {len(targets)} 个库（只读，不覆盖生产库）\n")
    results = []
    for p in targets:
        r = drill_one(p)
        results.append(r)
        flag = "✅" if r.get("ok") else "❌"
        if r.get("ok"):
            print(
                f"{flag} {r['db']:32s} 表{r['tables']:3d} 行{r['rows_src']:>10d} "
                f"integrity={r['integrity']} {r['seconds']}s"
            )
        else:
            print(f"{flag} {r['db']:32s} {r.get('reason', 'integrity/行数不一致')}")

    path = write_record(results)
    ok_n = sum(1 for r in results if r.get("ok"))
    print(f"\n结果：{ok_n}/{len(results)} 通过")
    print(f"记录已写入：{path.relative_to(PROJECT_ROOT).as_posix()}")
    return 0 if ok_n == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
