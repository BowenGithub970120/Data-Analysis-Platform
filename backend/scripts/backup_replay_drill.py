#!/usr/bin/env python3
"""SQLite 备份回放演练 (Backup Replay Drill)

目的（对应 ADR-050 / Phase 1「可观测性与可回滚地基」）：
  回答一个今天无人能答的问题——「如果现在必须从这堆 .db 恢复，能否成功、多久、多新鲜？」
    - RTO：校验耗时（秒）。replay 模式含复制耗时，verify 模式仅含校验耗时。
    - RPO：备份相对当前时刻的新鲜度（小时），仅当把 sources 当作备份评判（--judge-rpo）时适用。

铁律：
  - 绝不修改源。replay 模式所有校验都在临时副本上进行；verify 模式只读打开源。
  - 不删除任何文件。--temp 由调用方指定时不会被本脚本清理。

两种模式：
  verify（默认）：就地只读打开每个 .db → PRAGMA integrity_check + 抽样行数。
                  快、轻、对线上安全，适合日常安全巡检（默认扫 data/ + database/）。
  replay（--replay）：先把每个 .db（连同 -wal/-shm 伴生文件）复制到临时目录，
                  再在副本上校验。这才是真正的「恢复模拟」，用于验证实际备份可还原。
                  注意：对 4.1GB 的线上 data/ 跑 replay 会先复制全部数据，
                  请改用具体的备份目录（如 --source <backup_dir>）来演练。

退出码：全部校验通过且（若 --judge-rpo）在 RPO 内 → 0；否则 → 1。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    from backend.src.shared.core.paths import DATA_DIR, PROJECT_ROOT
except Exception:  # pragma: no cover - 独立运行时回退
    PROJECT_ROOT = Path(__file__).resolve().parents[2]
    DATA_DIR = PROJECT_ROOT / "data"

#: 默认扫描源：线上真相源 data/ + database/（85 个 .db / 约 4.1GB）。
DEFAULT_SOURCES = [str(DATA_DIR), str(PROJECT_ROOT / "database")]


def collect_db_files(sources: list[str]) -> list[Path]:
    """收集所有主 .db 文件（忽略 -wal/-shm 伴生），去重。"""
    files: list[Path] = []
    for src in sources:
        src = Path(src)
        if src.is_file() and src.suffix == ".db":
            files.append(src)
        elif src.is_dir():
            for p in sorted(src.rglob("*.db")):
                if p.name.endswith((".db-wal", ".db-shm")):
                    continue
                files.append(p)
    seen: set[Path] = set()
    out: list[Path] = []
    for f in files:
        r = f.resolve()
        if r not in seen:
            seen.add(r)
            out.append(f)
    return out


def _companions(db_path: Path) -> list[Path]:
    return [db_path.with_suffix(s) for s in (".db-wal", ".db-shm") if db_path.with_suffix(s).exists()]


def verify_db(target: Path, sample_tables: int = 5) -> tuple[bool, dict]:
    """在给定路径上跑 integrity_check + 抽样行数。返回 (ok, detail)。"""
    detail: dict = {"integrity": None, "tables_sampled": 0, "rows": {}}
    try:
        with sqlite3.connect(str(target)) as conn:
            cur = conn.cursor()
            cur.execute("PRAGMA integrity_check")
            rows = cur.fetchall()
            if rows and all(r[0] == "ok" for r in rows):
                detail["integrity"] = "ok"
            else:
                detail["integrity"] = "FAILED: " + "; ".join(str(r[0]) for r in rows[:5])
                return False, detail
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
            tables = [r[0] for r in cur.fetchall()]
            for t in tables[:sample_tables]:
                try:
                    cur.execute(f'SELECT COUNT(*) FROM "{t}"')
                    detail["rows"][t] = cur.fetchone()[0]
                    detail["tables_sampled"] += 1
                except sqlite3.Error:
                    pass
        return True, detail
    except sqlite3.Error as exc:
        detail["integrity"] = f"ERROR: {exc}"
        return False, detail


def run_drill(
    sources: list[str],
    *,
    temp_dir: str | None = None,
    replay: bool = False,
    rpo_hours: float | None = None,
    sample_tables: int = 5,
    judge_rpo: bool = False,
) -> dict:
    db_files = collect_db_files(sources)
    if not db_files:
        return {"ok": False, "error": "no_db_files", "sources": list(sources)}

    started = time.monotonic()
    total_bytes = 0
    failures: list[dict] = []
    verified = 0
    newest_mtime = 0.0
    tmp_root: Path | None = None

    if replay:
        tmp_root = Path(temp_dir) if temp_dir else Path(tempfile.mkdtemp(prefix="backup_drill_"))
        tmp_root.mkdir(parents=True, exist_ok=True)

    for db in db_files:
        try:
            m = db.stat().st_mtime
        except OSError:
            m = 0.0
        if m > newest_mtime:
            newest_mtime = m

        target = db
        if replay:
            target = tmp_root / db.name  # type: ignore[union-attr]
            try:
                shutil.copy2(db, target)
                total_bytes += db.stat().st_size
                for c in _companions(db):
                    try:
                        shutil.copy2(c, tmp_root / c.name)  # type: ignore[union-attr]
                    except OSError:
                        pass
            except OSError as exc:
                failures.append({"db": str(db), "stage": "copy", "error": str(exc)})
                continue

        ok, detail = verify_db(target, sample_tables=sample_tables)
        if ok:
            verified += 1
        else:
            failures.append({"db": str(db), "stage": "verify", "error": detail.get("integrity"), "detail": detail})

    elapsed = time.monotonic() - started
    report = {
        "mode": "replay" if replay else "verify_in_place",
        "ok": len(failures) == 0,
        "rto_seconds": round(elapsed, 3),
        "db_count": len(db_files),
        "verified": verified,
        "failures": failures,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / 1_048_576, 2) if total_bytes else 0,
        "newest_source_mtime": newest_mtime,
        "newest_source_age_hours": (
            round((datetime.now(timezone.utc).timestamp() - newest_mtime) / 3600.0, 2) if newest_mtime else None
        ),
    }
    if replay and tmp_root is not None:
        report["temp_dir"] = str(tmp_root)
    if judge_rpo and rpo_hours is not None and newest_mtime:
        age = (datetime.now(timezone.utc).timestamp() - newest_mtime) / 3600.0
        report["rpo_hours"] = rpo_hours
        report["within_rpo"] = age <= rpo_hours
        if not report["within_rpo"]:
            report["ok"] = False
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SQLite 备份回放演练")
    ap.add_argument("--source", action="append", default=None, help="源目录或文件（可重复）；默认 data/ + database/")
    ap.add_argument("--temp", default=None, help="replay 临时工作目录（默认系统 temp；指定后本脚本不清理）")
    ap.add_argument("--replay", action="store_true", help="真正的恢复模拟：复制到临时目录再校验（重，慎用线上目录）")
    ap.add_argument("--judge-rpo", action="store_true", help="把 sources 当作备份，按 RPO 判定 ok")
    ap.add_argument("--rpo-hours", type=float, default=None, help="仅当 --judge-rpo 时用于判定 RPO")
    ap.add_argument("--sample-tables", type=int, default=5, help="每个库抽样行数的表数量上限")
    ap.add_argument("--keep-temp", action="store_true", help="保留临时目录不删除")
    ap.add_argument("--json", action="store_true", help="仅输出 JSON（不打印其它）")
    ap.add_argument("--report-json", default=None, help="把报告另存为 JSON 到该路径")
    args = ap.parse_args(argv)

    sources = args.source if args.source else DEFAULT_SOURCES
    report = run_drill(
        sources,
        temp_dir=args.temp,
        replay=args.replay,
        rpo_hours=args.rpo_hours,
        sample_tables=args.sample_tables,
        judge_rpo=args.judge_rpo,
    )

    if not args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(report, ensure_ascii=False))
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # 仅清理自动创建的临时目录；--temp 由调用方拥有，绝不擅动。
    if args.replay and not args.keep_temp and args.temp is None and "temp_dir" in report:
        try:
            shutil.rmtree(report["temp_dir"], ignore_errors=True)
        except Exception:
            pass

    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
