"""crawl_log 结构化列迁移脚本（审计 R2/R6 / P0）。

目标：为 `data/app/unified.db::crawl_log` 增加 `exception_type`、`upstream_url` 列。

迁移机制说明：
- ORM 模型已更新（backend/src/db/models/crawl_log.py），应用启动时
  `init_db()` → `_ensure_missing_columns()` 会自动执行
  `ALTER TABLE crawl_log ADD COLUMN exception_type TEXT` 等（幂等）。
- 本脚本用于**不重启**即让线上库生效，或在启动自检前显式执行。
- ALTER ADD COLUMN 为追加/非破坏性操作；仍按铁律先备份 unified.db。

默认 dry-run，需 --apply 才写。
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("migrate_crawl_log_columns")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data"
UNIFIED_DB = DATA_DIR / "app" / "unified.db"
BACKUP_TAG_DIR = DATA_DIR / "cattle_global" / "_backups_cgfix_2026-08-27"

NEW_COLUMNS = [
    ("exception_type", "TEXT"),
    ("upstream_url", "TEXT"),
]


def _online_backup(src: Path, dest_dir: Path, tag: str) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = dest_dir / f"{src.stem}_{tag}_{ts}.db"
    src_conn = sqlite3.connect(str(src))
    try:
        dst_conn = sqlite3.connect(str(dest))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
    finally:
        src_conn.close()
    if not dest.exists() or dest.stat().st_size == 0:
        raise RuntimeError(f"backup produced empty file: {dest}")
    logger.info("backed up %s -> %s (%d bytes)", src, dest, dest.stat().st_size)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Add exception_type/upstream_url to crawl_log")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    if not UNIFIED_DB.exists():
        logger.error("unified.db not found: %s", UNIFIED_DB)
        raise SystemExit(2)

    conn = sqlite3.connect(str(UNIFIED_DB))
    try:
        existing = {r[1] for r in conn.execute("PRAGMA table_info(crawl_log)").fetchall()}
        logger.info("crawl_log existing columns: %s", sorted(existing))
        to_add = [c for c, _ in NEW_COLUMNS if c not in existing]
        logger.info("columns to add: %s", to_add)

        if dry_run:
            for col, ctype in NEW_COLUMNS:
                status = "exists" if col in existing else "will-add"
                logger.info("[dry-run] %s %s (%s) -> %s", col, ctype, status, "skip" if col in existing else "ALTER")
            logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
            return

        if to_add:
            _online_backup(UNIFIED_DB, BACKUP_TAG_DIR, "pre_crawl_log_columns")
            for col, ctype in NEW_COLUMNS:
                if col not in existing:
                    conn.execute(f"ALTER TABLE crawl_log ADD COLUMN {col} {ctype}")
                    logger.info("ALTER TABLE crawl_log ADD COLUMN %s %s", col, ctype)
            conn.commit()

        after = {r[1] for r in conn.execute("PRAGMA table_info(crawl_log)").fetchall()}
        missing = [c for c, _ in NEW_COLUMNS if c not in after]
        if missing:
            logger.error("VERIFY FAILED: columns still missing: %s", missing)
            raise SystemExit(1)
        logger.info("VERIFY OK: crawl_log now has columns %s", sorted(after))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
