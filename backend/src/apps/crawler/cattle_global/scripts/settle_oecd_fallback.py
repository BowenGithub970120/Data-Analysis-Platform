"""oecd_meat_consumption 存量 fallback 数据清理与诚实标注脚本（审计 #1 / P0）。

背景：OECD API 失败时 fallback 硬编码估算值全量覆盖生产库（2010-2024 伪装 is_forecast=0、
2025-2033 打 is_forecast=1），历史段与 API 真值不可区分。Cody 已在代码侧禁止 fallback 写库，
但 240 行存量仍是旧 fallback 数据。

处理（仅数据层，不改代码）：
1. 备份 cattle_global.db。
2. 若表缺 `source` 列则 ALTER 补列（TEXT DEFAULT ''）。
3. DELETE `year > 2026` 的未来行（2027-2033 共 70 行）。
4. 对剩余行统一 `is_forecast=1, source='HARDCODED_FALLBACK'`（诚实标注，等待真实 API 采集覆盖）。
5. 验证：无未来年份、全部 is_forecast=1、source 已标注。

铁律：先备份、默认 dry-run、需 --apply 才写。
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("settle_oecd_fallback")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"
DB = DATA_DIR / "cattle_global.db"
BACKUP_TAG_DIR = DATA_DIR / "_backups_cgfix_2026-08-27"
TABLE = "oecd_meat_consumption"
CUTOFF_YEAR = 2026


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
    parser = argparse.ArgumentParser(description="Clean + honestly mark OECD fallback data")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    conn = sqlite3.connect(str(DB))
    try:
        cur = conn.cursor()
        cols = {r[1] for r in cur.execute(f"PRAGMA table_info({TABLE})").fetchall()}
        total = cur.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
        future = cur.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE year > {CUTOFF_YEAR}").fetchone()[0]
        logger.info(
            "oecd table total=%d future(years>%d)=%d cols_has_source=%s", total, CUTOFF_YEAR, future, "source" in cols
        )

        if dry_run:
            logger.info("[dry-run] would:")
            if "source" not in cols:
                logger.info("  - ALTER TABLE %s ADD COLUMN source TEXT DEFAULT ''", TABLE)
            logger.info("  - DELETE %d future rows (year > %d)", future, CUTOFF_YEAR)
            logger.info("  - UPDATE remaining %d rows SET is_forecast=1, source='HARDCODED_FALLBACK'", total - future)
            logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
            return

        _online_backup(DB, BACKUP_TAG_DIR, "pre_oecd_fallback_clean")

        if "source" not in cols:
            cur.execute(f"ALTER TABLE {TABLE} ADD COLUMN source TEXT DEFAULT ''")
            logger.info("added source column to %s", TABLE)
        cur.execute(f"DELETE FROM {TABLE} WHERE year > {CUTOFF_YEAR}")
        deleted = cur.rowcount
        cur.execute(f"UPDATE {TABLE} SET is_forecast=1, source='HARDCODED_FALLBACK'")
        updated = cur.rowcount
        conn.commit()
        logger.info("deleted %d future rows; marked %d rows is_forecast=1/source=HARDCODED_FALLBACK", deleted, updated)

        # ── 验证 ──
        remain_future = cur.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE year > {CUTOFF_YEAR}").fetchone()[0]
        not_forecast = cur.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE is_forecast != 1").fetchone()[0]
        no_source = cur.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE source != 'HARDCODED_FALLBACK'").fetchone()[0]
        after_total = cur.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
        logger.info(
            "verify: total=%d future=%d not_forecast=%d missing_source=%d",
            after_total,
            remain_future,
            not_forecast,
            no_source,
        )
        ok = remain_future == 0 and not_forecast == 0 and no_source == 0
        if not ok:
            logger.error("VERIFY FAILED")
            raise SystemExit(1)
        logger.info("VERIFY OK: OECD data cleaned & honestly marked (total=%d, no future years)", after_total)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
