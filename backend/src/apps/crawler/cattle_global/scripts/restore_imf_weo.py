"""imf_weo 数据回灌脚本（审计 #6 / P0）。

背景：`cattle_global.db::imf_weo` 生产库被清空（480 → 0 行）。
`_backups_fake_residual_2026-08-17/cattle_global.db` 备份含 480 行可回灌。

铁律：
1. 任何对 data/ 下生产库的写操作必须先备份原库。
2. 脚本支持 --dry-run，默认 dry-run，需显式 --apply 才真正写入。

使用方式（项目根目录）：
  python -m backend.src.apps.crawler.cattle_global.scripts.restore_imf_weo --dry-run
  python -m backend.src.apps.crawler.cattle_global.scripts.restore_imf_weo --apply
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("restore_imf_weo")

# 项目根目录（scripts/ 位于 cattle_global 下，向上 6 层到项目根）
#   scripts -> cattle_global -> crawler -> apps -> src -> backend -> 项目根
_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"

PROD_DB = DATA_DIR / "cattle_global.db"
BACKUP_SRC = DATA_DIR / "_backups_fake_residual_2026-08-17" / "cattle_global.db"
BACKUP_TAG_DIR = DATA_DIR / "_backups_cgfix_2026-08-27"

TABLE = "imf_weo"
EXPECTED_ROWS = 480


def _online_backup(src: Path, dest_dir: Path, tag: str) -> Path:
    """在线备份 SQLite 数据库（conn.backup），返回备份路径。

    即使源库处于 WAL 模式/有其他连接，也能生成一致性快照。
    """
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
    # 校验备份非空
    if not dest.exists() or dest.stat().st_size == 0:
        raise RuntimeError(f"backup produced empty file: {dest}")
    logger.info("backed up %s -> %s (%d bytes)", src, dest, dest.stat().st_size)
    return dest


def _schema(conn: sqlite3.Connection, table: str) -> list[tuple]:
    return conn.execute(f"PRAGMA table_info({table})").fetchall()


def _common_columns(src_schema, dst_schema) -> list[str]:
    src_cols = {r[1] for r in src_schema}
    common = [r[1] for r in dst_schema if r[1] in src_cols and r[1] not in ("id",)]
    return common


def _copy_rows(src_conn, dst_conn, table: str, cols: list[str], dry_run: bool) -> int:
    col_list = ",".join(f'"{c}"' for c in cols)
    rows = src_conn.execute(f"SELECT {col_list} FROM {table}").fetchall()
    placeholders = ",".join("?" for _ in cols)
    n = len(rows)
    if dry_run:
        logger.info("[dry-run] would INSERT %d rows into %s (cols=%s)", n, table, cols)
        return n
    # 目标表清空后再插入（回灌语义：恢复到备份时的完整 480 行）
    dst_conn.execute(f"DELETE FROM {table}")
    dst_conn.executemany(
        f'INSERT INTO "{table}" ({col_list}) VALUES ({placeholders})',
        rows,
    )
    dst_conn.commit()
    logger.info("INSERT %d rows into %s", n, table)
    return n


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore imf_weo table from 8/17 backup")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="真正执行写入（默认 dry-run，仅打印计划）",
    )
    args = parser.parse_args()
    dry_run = not args.apply

    if not PROD_DB.exists():
        logger.error("prod db not found: %s", PROD_DB)
        raise SystemExit(2)
    if not BACKUP_SRC.exists():
        logger.error("backup source not found: %s", BACKUP_SRC)
        raise SystemExit(2)

    logger.info("prod db: %s", PROD_DB)
    logger.info("backup src: %s", BACKUP_SRC)

    # 1) 校验备份中 imf_weo 行数
    src_conn = sqlite3.connect(str(BACKUP_SRC))
    try:
        src_count = src_conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    finally:
        src_conn.close()
    if src_count != EXPECTED_ROWS:
        logger.warning(
            "backup imf_weo rows = %d, expected %d — continuing anyway but flagging",
            src_count,
            EXPECTED_ROWS,
        )
    logger.info("backup imf_weo rows: %d", src_count)

    # 2) 备份目标库（无论 dry-run 都建议先记录计划；apply 时必须备份）
    if dry_run:
        logger.info("[dry-run] skip actual backup of prod db")
    else:
        _online_backup(PROD_DB, BACKUP_TAG_DIR, "pre_imf_weo_restore")

    # 3) 读取源 schema 与目标 schema，找公共列（去掉主键 id）
    src_conn = sqlite3.connect(str(BACKUP_SRC))
    dst_conn = sqlite3.connect(str(PROD_DB))
    try:
        src_schema = _schema(src_conn, TABLE)
        dst_schema = _schema(dst_conn, TABLE)
        logger.info("src schema: %s", [r[1] for r in src_schema])
        logger.info("dst schema: %s", [r[1] for r in dst_schema])
        if not src_schema or not dst_schema:
            logger.error("table %s missing in backup or prod", TABLE)
            raise SystemExit(2)
        cols = _common_columns(src_schema, dst_schema)
        if not cols:
            logger.error("no common non-id columns between src and dst schemas — abort")
            raise SystemExit(2)

        before = dst_conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
        logger.info("prod imf_weo rows before: %d", before)

        inserted = _copy_rows(src_conn, dst_conn, TABLE, cols, dry_run)

        after = dst_conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
        logger.info("prod imf_weo rows after: %d", after)
        if not dry_run:
            if after != EXPECTED_ROWS:
                logger.error("VERIFY FAILED: expected %d rows, got %d", EXPECTED_ROWS, after)
                raise SystemExit(1)
            logger.info("VERIFY OK: imf_weo restored to %d rows", after)
            logger.info("inserted=%d before=%d after=%d", inserted, before, after)
    finally:
        src_conn.close()
        dst_conn.close()


if __name__ == "__main__":
    main()
