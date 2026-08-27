"""crawl_checkpoint UUID 垃圾行清理脚本（审计 R1 / P0）。

背景：`SqlFetchTaskRepository.save()` 曾把 `task_id.split(':')[1]`（uuid.hex[:12]）
当作 table_name 写入 crawl_checkpoint，导致 `data/app/unified.db` 中 2683/2870 行
为 UUID 垃圾行（无界增长，污染源健康度统计）。

清理策略：
- 目标表：unified.db::crawl_checkpoint（主应用库，SQLAlchemy 主引擎）。
- 删除条件：table_name 匹配 `^[0-9a-f]{12}$` 且**不是真实表**（构建真实表清单防御误删）。
- 只动 crawl_checkpoint 表，其余表不动。

铁律：先备份 unified.db（在线备份）→ 再删除 → 报告删除行数。
默认 dry-run，需 --apply 才写。
"""

from __future__ import annotations

import argparse
import logging
import re
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("clean_checkpoint_uuid_rows")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data"
UNIFIED_DB = DATA_DIR / "app" / "unified.db"
BACKUP_TAG_DIR = DATA_DIR / "cattle_global" / "_backups_cgfix_2026-08-27"

UUID12_RE = re.compile(r"^[0-9a-f]{12}$")


def _build_real_table_set() -> set[str]:
    """扫描 data/ 下所有 SQLite 库的真实表名，构造防御清单。"""
    real: set[str] = set()
    for dbpath in DATA_DIR.rglob("*.db"):
        if dbpath.name.endswith(("-wal", "-shm")) or "_backups_cgfix_" in str(dbpath):
            continue
        try:
            conn = sqlite3.connect(str(dbpath))
            try:
                for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
                    if not t.startswith("sqlite_"):
                        real.add(t)
            finally:
                conn.close()
        except Exception:  # noqa: BLE001
            pass
    return real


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
    parser = argparse.ArgumentParser(description="Clean UUID garbage rows in crawl_checkpoint")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    if not UNIFIED_DB.exists():
        logger.error("unified.db not found: %s", UNIFIED_DB)
        raise SystemExit(2)

    real_tables = _build_real_table_set()
    logger.info("real table set size: %d (defensive whitelist)", len(real_tables))

    conn = sqlite3.connect(str(UNIFIED_DB))
    try:
        total = conn.execute("SELECT COUNT(*) FROM crawl_checkpoint").fetchone()[0]
        logger.info("crawl_checkpoint total rows: %d", total)

        # 找出 UUID 行：regex 匹配 且 不在真实表清单
        rows = conn.execute("SELECT id, source_name, table_name FROM crawl_checkpoint").fetchall()
        uuid_ids: list[int] = []
        protected = 0
        for row_id, source, table in rows:
            if UUID12_RE.match(table or ""):
                if table in real_tables:
                    protected += 1
                    logger.warning(
                        "UUID-looking '%s' IS a real table (source=%s) — protected, not deleted",
                        table,
                        source,
                    )
                else:
                    uuid_ids.append(row_id)
        logger.info("UUID garbage rows to delete: %d (protected real tables: %d)", len(uuid_ids), protected)

        if dry_run:
            logger.info("[dry-run] would DELETE %d rows from crawl_checkpoint", len(uuid_ids))
            logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
            return

        # 备份 unified.db
        _online_backup(UNIFIED_DB, BACKUP_TAG_DIR, "pre_checkpoint_uuid_cleanup")

        # 删除
        if uuid_ids:
            placeholders = ",".join("?" for _ in uuid_ids)
            cur = conn.execute(f"DELETE FROM crawl_checkpoint WHERE id IN ({placeholders})", uuid_ids)
            conn.commit()
            logger.info("deleted %d rows", cur.rowcount)
        else:
            logger.info("no UUID rows to delete")

        # 验证
        remaining = conn.execute("SELECT COUNT(*) FROM crawl_checkpoint").fetchone()[0]
        remaining_uuid = conn.execute(
            "SELECT COUNT(*) FROM crawl_checkpoint WHERE table_name GLOB "
            "'[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'"
        ).fetchone()[0]
        logger.info("after cleanup: total=%d uuid-looking=%d", remaining, remaining_uuid)
        if remaining_uuid != 0:
            logger.error("VERIFY FAILED: still %d uuid-looking rows remain", remaining_uuid)
            raise SystemExit(1)
        logger.info("VERIFY OK: crawl_checkpoint now has %d rows, no UUID garbage", remaining)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
