"""unified.db 残留 test 表清理脚本（数据收尾 #3）。

背景：unified.db 残留 `test`/`test_ddl`/`test_tbl` 三个空测试表（0 行），
疑似历史开发残留，污染主应用库。

前置检查（已人工确认）：
- 三表均为 0 行。
- 无其它表通过外键引用 test*（PRAGMA foreign_key_list 全扫，仅 quant_backtest_orders/
  positions→quant_backtests，与残留 test 无关）。
- backend 代码无对 test/test_ddl/test_tbl 的读写引用。

处理：备份 unified.db → DROP test / test_ddl / test_tbl → 验证不存在。

铁律：先备份、默认 dry-run、需 --apply 才写。
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("clean_unified_test_tables")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data"
DB = DATA_DIR / "app" / "unified.db"
BACKUP_TAG_DIR = DATA_DIR / "cattle_global" / "_backups_cgfix_2026-08-27"

TARGET_TABLES = ("test", "test_ddl", "test_tbl")


def _online_backup(src: Path, dest_dir: Path, tag: str) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = dest_dir / f"{src.stem}_{tag}_{ts}.db"
    s = sqlite3.connect(str(src))
    try:
        d = sqlite3.connect(str(dest))
        try:
            s.backup(d)
        finally:
            d.close()
    finally:
        s.close()
    if not dest.exists() or dest.stat().st_size == 0:
        raise RuntimeError(f"backup produced empty file: {dest}")
    logger.info("backed up %s -> %s (%d bytes)", src, dest, dest.stat().st_size)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Drop residual test tables in unified.db")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    conn = sqlite3.connect(str(DB))
    try:
        cur = conn.cursor()
        present = []
        for t in TARGET_TABLES:
            exists = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
            if exists:
                rows = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                present.append((t, rows))
                logger.info("found residual table %s (rows=%d)", t, rows)
        if not present:
            logger.info("no residual test tables found — nothing to do")
            return

        if dry_run:
            for t, rows in present:
                logger.info("[dry-run] would DROP TABLE %s (rows=%d)", t, rows)
            logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
            return

        _online_backup(DB, BACKUP_TAG_DIR, "pre_unified_drop_test_tables")
        for t, rows in present:
            cur.execute(f'DROP TABLE IF EXISTS "{t}"')
            logger.info("dropped table %s", t)
        conn.commit()

        # 验证
        remaining = []
        for t in TARGET_TABLES:
            exists = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
            if exists:
                remaining.append(t)
        if remaining:
            logger.error("VERIFY FAILED: still present: %s", remaining)
            raise SystemExit(1)
        logger.info("VERIFY OK: residual test tables dropped")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
