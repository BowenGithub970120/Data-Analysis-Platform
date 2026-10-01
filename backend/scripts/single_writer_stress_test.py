"""单写者压测：定位 SQLite 单写者天花板（Phase 2 动作 2 / Phase 4 判据）。

不触碰活库：若传 --db，先复制到临时目录再压测，原库只读。
用途：用现网可复现的并发写负载，判断 ART 是否真撞 SQLite 单写者上限；
      这是 ADR-047 层 3「按需热层」是否启动的客观判据——没撞就不毕业。

用法：
  python backend/scripts/single_writer_stress_test.py [--db <live.db>] [--json] [--report-json PATH]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

PER_LEVEL = 5000
LEVELS = [1, 4, 8, 16]
ROW_BLOB = b"x" * 256

# 与线上一致的下限（见 shared/core/sqlite_pragmas.py）：高 busy_timeout 下
# 并发写者会串行化而非报错，吞吐是否塌陷才是天花板信号。
BUSY_TIMEOUT_MS = 30000


def _setup(tmp: Path) -> None:
    con = sqlite3.connect(str(tmp), timeout=30)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
        con.execute("CREATE TABLE IF NOT EXISTS _stress (k INTEGER PRIMARY KEY, v BLOB)")
        con.commit()
    finally:
        con.close()


def _worker(tmp: Path, n: int, wid: int, errors: list[str]) -> None:
    con = sqlite3.connect(str(tmp), timeout=30)
    try:
        con.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
        # k 按 worker 偏移，避免多写者主键冲突（各 worker 负责互不重叠的 k 段）
        base = wid * n
        for start in range(0, n, 500):
            batch = min(500, n - start)
            try:
                con.execute("BEGIN IMMEDIATE")
                con.executemany(
                    "INSERT INTO _stress(k,v) VALUES(?,?)",
                    [(base + i, ROW_BLOB) for i in range(start, start + batch)],
                )
                con.commit()
            except sqlite3.OperationalError as e:
                con.rollback()
                errors.append(str(e)[:80])
    finally:
        con.close()


def _clear(tmp: Path) -> None:
    """每级压测前清空 _stress，避免与上一级的 k 段重叠导致主键冲突。"""
    con = sqlite3.connect(str(tmp), timeout=30)
    try:
        con.execute("DELETE FROM _stress")
        con.commit()
    finally:
        con.close()


def _run(tmp: Path) -> list[dict]:
    results: list[dict] = []
    for lvl in LEVELS:
        _clear(tmp)
        errors: list[str] = []
        t0 = time.time()
        threads = [threading.Thread(target=_worker, args=(tmp, PER_LEVEL, wid, errors)) for wid in range(lvl)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        wall = time.time() - t0
        total = lvl * PER_LEVEL
        results.append(
            {
                "writers": lvl,
                "writes": total,
                "wall_seconds": round(wall, 3),
                "writes_per_s": round(total / wall, 1),
                "busy_errors": len(errors),
            }
        )
    return results


def _verdict(levels: list[dict]) -> str:
    base = levels[0]["writes_per_s"]
    top = levels[-1]["writes_per_s"]
    if any(l["busy_errors"] > 0 for l in levels):
        return "出现 SQLITE_BUSY：写竞争致锁等待，需控制并发写者或考虑热层。"
    if top < base * 0.6:
        return "检测到明显写竞争：并发写者增加时吞吐显著下滑，单写者天花板显著。"
    return "未明显撞天花板：并发写者吞吐未塌陷（串行化但可持续），当前负载可维持；继续观测，暂不启动热层。"


def _print(rep: dict) -> None:
    print(f"源: {rep['source']}  journal={rep['journal_mode']}")
    print(f"{'writers':>8} {'writes':>10} {'wall_s':>8} {'writes/s':>12} {'busy':>5}")
    for l in rep["levels"]:
        print(
            f"{l['writers']:>8} {l['writes']:>10} {l['wall_seconds']:>8} {l['writes_per_s']:>12} {l['busy_errors']:>5}"
        )
    print("\n判定:", rep["verdict"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None, help="可选活库路径；提供则先复制再压测，绝不写原库")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report-json", default=None)
    args = ap.parse_args()

    tmp: Path
    if args.db:
        src = Path(args.db)
        tmp = Path(tempfile.mkdtemp()) / (src.stem + "_stress.db")
        shutil.copy2(src, tmp)
        for ext in (".db-wal", ".db-shm"):
            s = src.with_name(src.stem + ext)
            if s.exists():
                shutil.copy2(s, tmp.with_name(tmp.stem + ext))
    else:
        tmp = Path(tempfile.mkdtemp()) / "fresh_stress.db"

    try:
        _setup(tmp)
        levels = _run(tmp)
    finally:
        for ext in ("", "-wal", "-shm", "-journal"):
            p = tmp.with_name(tmp.stem + ext) if ext else tmp
            try:
                p.unlink()
            except FileNotFoundError:
                pass
        try:
            tmp.parent.rmdir()
        except OSError:
            pass

    rep = {
        "tool": "single_writer_stress_test",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source": args.db or "(fresh temp db)",
        "journal_mode": "WAL",
        "per_level": PER_LEVEL,
        "levels": levels,
        "verdict": _verdict(levels),
    }
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        _print(rep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
