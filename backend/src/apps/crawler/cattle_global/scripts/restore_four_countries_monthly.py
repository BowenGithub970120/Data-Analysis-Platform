"""4 国月度表恢复脚本（审计 #5 / P0）。

背景：korea/mexico/paraguay/south_africa 4 个独立源的真实月度数据表被删除
（独立库仅剩 _fetch_state + crawl_checkpoint，无任何数据表），其 8 张月度表
在 cattle_fao.db 中被 FAOSTAT 年度数据同名校名占据（source='FAOSTAT'）。

证据：
- 生产库 crawl_checkpoint 记录 8 张月度表（korea_hanwoo/korea_imports、
  mexico_slaughter/mexico_exports、paraguay_slaughter/paraguay_exports、
  south_africa_slaughter/south_africa_exports），last_key=2025-12-01。
- `_backups_faostat/cattle_{country}_20260817_1419*.db`（8/17 14:19 备份）含
  上述 8 张表的完整月度数据（96/105/103 行，2018-01-01 ~ 2025-12-01）。
- `*_inventory` 表在 14:19 备份中为 0 行（月度数据不存在），仅 FAOSTAT 年度
  数据存在于 cattle_fao.db。

恢复策略（选"不丢数据"方案）：
- 目标库 = 各独立库（cattle_{country}.db，DB_PATHS 中 korea/mexico/paraguay/south_africa
  的天然归属），月度表恢复到独立库，与 cattle_fao.db 中 FAOSTAT 年度表**不冲突**（不同库）。
- cattle_fao.db 中 FAOSTAT 年度表**不动**（保留年度数据）。
- *_inventory 月度数据在备份中不存在 → 不臆造，保留 cattle_fao.db 年度数据并明确报告。

铁律：任何写操作前先备份目标库；脚本默认 dry-run，需 --apply 才写。
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("restore_four_countries_monthly")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"
BACKUP_TAG_DIR = DATA_DIR / "_backups_cgfix_2026-08-27"

# 14:19 备份（含月度数据）→ 目标独立库
SOURCE_BACKUPS = {
    "korea": DATA_DIR / "_backups_faostat" / "cattle_korea_20260817_141931.db",
    "mexico": DATA_DIR / "_backups_faostat" / "cattle_mexico_20260817_141924.db",
    "paraguay": DATA_DIR / "_backups_faostat" / "cattle_paraguay_20260817_141926.db",
    "south_africa": DATA_DIR / "_backups_faostat" / "cattle_south_africa_20260817_141929.db",
}
TARGET_DBS = {
    "korea": DATA_DIR / "cattle_korea.db",
    "mexico": DATA_DIR / "cattle_mexico.db",
    "paraguay": DATA_DIR / "cattle_paraguay.db",
    "south_africa": DATA_DIR / "cattle_south_africa.db",
}

# 月度表清单（含备份行数与期望行数；与生产 checkpoint 对齐）
# korea_hanwoo=96, korea_imports=105, mexico_slaughter=96, mexico_exports=103,
# paraguay_slaughter=96, paraguay_exports=103, south_africa_slaughter=96, south_africa_exports=105
TABLES_PER_COUNTRY = {
    "korea": [
        ("korea_hanwoo", 96),
        ("korea_imports", 105),
    ],
    "mexico": [
        ("mexico_slaughter", 96),
        ("mexico_exports", 103),
    ],
    "paraguay": [
        ("paraguay_slaughter", 96),
        ("paraguay_exports", 103),
    ],
    "south_africa": [
        ("south_africa_slaughter", 96),
        ("south_africa_exports", 105),
    ],
}

# *_inventory 月度数据确认缺失（仅用于报告，不参与恢复）
INVENTORY_GAP_NOTE = (
    "korea_inventory/mexico_inventory/paraguay_inventory/south_africa_inventory "
    "在 14:19 备份中为 0 行（月度数据不存在），FAOSTAT 年度数据保留在 cattle_fao.db；"
    "未在独立库臆造月度表。"
)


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


def _copy_table(src_conn, dst_conn, table: str, expected_rows: int, dry_run: bool) -> int:
    """从源库复制整张表（含 DDL）到目标库。返回实际行数。"""
    ddl_row = src_conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    if not ddl_row or not ddl_row[0]:
        raise RuntimeError(f"source DDL missing for table {table}")
    ddl = ddl_row[0]

    # 校验源行数
    src_count = src_conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    if src_count != expected_rows:
        logger.warning("table %s source rows=%d expected=%d", table, src_count, expected_rows)

    # 目标库已有同名表？(独立库当前不应有数据表，但防御)
    dst_exists = dst_conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    if dst_exists:
        raise RuntimeError(
            f"target table {table} already exists in target DB — abort to avoid overwrite; manual review required"
        )

    # 读取列（排除 sqlite 自动 id？不，保留全部列以忠实还原）
    cols = [r[1] for r in src_conn.execute(f"PRAGMA table_info({table})").fetchall()]
    col_list = ",".join(f'"{c}"' for c in cols)
    rows = src_conn.execute(f"SELECT {col_list} FROM {table}").fetchall()
    placeholders = ",".join("?" for _ in cols)

    if dry_run:
        logger.info("[dry-run] would CREATE TABLE %s + INSERT %d rows -> target", table, len(rows))
        return len(rows)

    dst_conn.execute(ddl)
    if rows:
        dst_conn.executemany(f'INSERT INTO "{table}" ({col_list}) VALUES ({placeholders})', rows)
    dst_conn.commit()

    # 验证
    dst_count = dst_conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    logger.info("table %s restored: %d rows (expected %d)", table, dst_count, expected_rows)
    return dst_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore 4-country monthly tables")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    # ── 前置校验：源备份存在 ──
    missing = [str(p) for c, p in SOURCE_BACKUPS.items() if not p.exists()]
    if missing:
        logger.error("missing source backups: %s", missing)
        logger.error("ABORT: 备份文件缺失，暂停并报告，不强行写入")
        raise SystemExit(2)

    # ── dry-run 计划输出 ──
    logger.info("========== RESTORE PLAN (dry-run=%s) ==========", dry_run)
    total_src = 0
    for country, tables in TABLES_PER_COUNTRY.items():
        src = SOURCE_BACKUPS[country]
        dst = TARGET_DBS[country]
        logger.info("country=%s", country)
        logger.info("  source: %s", src)
        logger.info("  target: %s", dst)
        for table, expected in tables:
            # 现库是否已有同名表（冲突检测）
            exists = False
            if dst.exists():
                conn = sqlite3.connect(str(dst))
                try:
                    exists = (
                        conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
                        is not None
                    )
                finally:
                    conn.close()
            conflict = "CONFLICT(同名年度表?)" if exists else "no-conflict"
            logger.info(
                "    table=%-24s expected=%4d  target-state=%s",
                table,
                expected,
                conflict,
            )
            total_src += expected
    logger.info("total rows to restore: %d", total_src)
    logger.info("NOTE: %s", INVENTORY_GAP_NOTE)
    logger.info("NOTE: FAOSTAT 年度表保留在 cattle_fao.db，本脚本不触碰 cattle_fao.db。")
    logger.info("================================================")

    if dry_run:
        logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
        return

    # ── apply：先备份所有目标库，再逐表恢复 ──
    for country, tables in TABLES_PER_COUNTRY.items():
        dst = TARGET_DBS[country]
        if not dst.exists():
            logger.error("target db missing: %s", dst)
            raise SystemExit(2)
        _online_backup(dst, BACKUP_TAG_DIR, f"pre_4country_restore_{country}")

    for country, tables in TABLES_PER_COUNTRY.items():
        src = SOURCE_BACKUPS[country]
        dst = TARGET_DBS[country]
        src_conn = sqlite3.connect(str(src))
        dst_conn = sqlite3.connect(str(dst))
        try:
            for table, expected in tables:
                _copy_table(src_conn, dst_conn, table, expected, dry_run=False)
        finally:
            src_conn.close()
            dst_conn.close()

    # ── 最终验证 ──
    ok = True
    for country, tables in TABLES_PER_COUNTRY.items():
        dst = TARGET_DBS[country]
        conn = sqlite3.connect(str(dst))
        try:
            for table, expected in tables:
                n = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                status = "OK" if n == expected else "MISMATCH"
                if n != expected:
                    ok = False
                logger.info("VERIFY %s.%s = %d (expected %d) [%s]", country, table, n, expected, status)
        finally:
            conn.close()
    if not ok:
        logger.error("VERIFY FAILED: 存在行数不符，请人工复核")
        raise SystemExit(1)
    logger.info("VERIFY ALL OK: 8 张月度表恢复完成")
    logger.info("NOTE: %s", INVENTORY_GAP_NOTE)


if __name__ == "__main__":
    main()
