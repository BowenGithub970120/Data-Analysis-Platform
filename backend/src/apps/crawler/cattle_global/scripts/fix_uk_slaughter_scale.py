"""uk_slaughterings 量纲修复脚本（审计 #18 量纲 / 数据收尾 #4）。

调查结论（已实测 Defra 机器可读 CSV，2026-08-13 发布）：
- data_type='slaughterings'  → unit='thousand head'（千头）→ 存量值如 9.76/52.501 为千头，
  head_count 应为实际头数 → ×1000 取整。
- data_type='slaughter'      → 大写类别（STEER/COW/HEIFER…），head_count 已是实际整数头数
  （范围 0~1,071,713），来自另一解析路径 → **不改**。
- data_type='dressed_carcasse_weight' → unit='kg/head'（每头胴体重，如 298.3 kg），**不是头数**，
  是解析错位混入 head_count 的其它单位 → 按"其他单位"处理：head_count 置 NULL（诚实标注，
  不做 ×1000 盲目换算）；数据已由 data_type 列标注为胴体重。
- data_type='production'     → head_count 已 NULL，production_kt 承载千吨 → **不改**。

处理：
1. 备份 cattle_uk.db。
2. UPDATE data_type='slaughterings' 的 head_count = CAST(ROUND(head_count*1000) AS INTEGER)。
3. UPDATE data_type='dressed_carcasse_weight' 的 head_count = NULL。
4. 验证：无小数 head_count、无负数、max<50M（Tessa test_uk_slaughterings_head_count_integer/
   plausible 应通过）。

铁律：先备份、默认 dry-run、需 --apply 才写。
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("fix_uk_slaughter_scale")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"
DB = DATA_DIR / "cattle_uk.db"
BACKUP_TAG_DIR = DATA_DIR / "_backups_cgfix_2026-08-27"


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
    parser = argparse.ArgumentParser(description="Fix uk_slaughterings head_count magnitude")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    conn = sqlite3.connect(str(DB))
    try:
        cur = conn.cursor()
        slaughterings = cur.execute(
            "SELECT COUNT(*) FROM uk_slaughterings WHERE data_type='slaughterings' AND head_count IS NOT NULL"
        ).fetchone()[0]
        dressed = cur.execute(
            "SELECT COUNT(*) FROM uk_slaughterings WHERE data_type='dressed_carcasse_weight' AND head_count IS NOT NULL"
        ).fetchone()[0]
        frac = cur.execute(
            "SELECT COUNT(*) FROM uk_slaughterings WHERE head_count IS NOT NULL AND head_count != CAST(head_count AS INTEGER)"
        ).fetchone()[0]
        logger.info(
            "uk_slaughterings: slaughterings_rows=%d dressed_rows=%d fractional_head_count=%d",
            slaughterings,
            dressed,
            frac,
        )

        if dry_run:
            logger.info("[dry-run] would:")
            logger.info("  - UPDATE %d 'slaughterings' rows: head_count = ROUND(head_count*1000)", slaughterings)
            logger.info("  - UPDATE %d 'dressed_carcasse_weight' rows: head_count = NULL", dressed)
            logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
            return

        _online_backup(DB, BACKUP_TAG_DIR, "pre_uk_slaughter_scale")

        # 千头 → 实际头数
        cur.execute(
            "UPDATE uk_slaughterings SET head_count = CAST(ROUND(head_count * 1000) AS INTEGER) "
            "WHERE data_type='slaughterings' AND head_count IS NOT NULL"
        )
        n1 = cur.rowcount
        # 胴体重行：head_count 置 NULL（非头数，诚实标注）
        cur.execute(
            "UPDATE uk_slaughterings SET head_count = NULL "
            "WHERE data_type='dressed_carcasse_weight' AND head_count IS NOT NULL"
        )
        n2 = cur.rowcount
        conn.commit()
        logger.info("scaled %d slaughterings rows (x1000); nulled %d dressed_carcasse_weight rows", n1, n2)

        # ── 验证（对齐 Tessa test_data_integrity.py 断言）──
        frac_after = cur.execute(
            "SELECT COUNT(*) FROM uk_slaughterings WHERE head_count IS NOT NULL AND head_count != CAST(head_count AS INTEGER)"
        ).fetchone()[0]
        neg = cur.execute("SELECT COUNT(*) FROM uk_slaughterings WHERE head_count < 0").fetchone()[0]
        absurd = cur.execute("SELECT COUNT(*) FROM uk_slaughterings WHERE head_count > 50000000").fetchone()[0]
        mx = cur.execute("SELECT MAX(head_count) FROM uk_slaughterings WHERE head_count IS NOT NULL").fetchone()[0]
        logger.info("verify: fractional=%d negative=%d absurd(>50M)=%d max=%s", frac_after, neg, absurd, mx)
        ok = frac_after == 0 and neg == 0 and absurd == 0
        if not ok:
            logger.error("VERIFY FAILED")
            raise SystemExit(1)
        logger.info("VERIFY OK: uk_slaughterings head_count now all integer/NULL, range sane")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
