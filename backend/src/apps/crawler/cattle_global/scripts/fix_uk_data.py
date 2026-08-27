"""UK 存量数据修复脚本（审计 #18/#19 / P0）。

两类修复：
a) `uk_retail_prices.price_gbp_per_kg` 单位错标（303~4744，实为便士/公斤 pence/kg）。
   证据：uk_defra.py 从 AHDB Excel 直接读价格列写入 price_gbp_per_kg 未做换算；
   AHDB 同源的 uk_deadweight_prices 列名为 price_p_per_kg（即便士/kg）；
   实测换算 /100 后 fillet steak=47.44 GBP/kg、mince=3.03 GBP/kg 均为合理零售价。
   → 换算因子 = 1/100（pence → GBP）。
b) `uk_slaughterings` 未来日期 132 行（2026-09-01 ~ 2026-12-01）。
   实测 Defra 最新 CSV（2026-08-13 发布）月份只到 Jul-26，上游不可能发布未来数据；
   未来行 category（SOWS_AND_BOARS/HEAVY_CALF 等大写）与当前 adapter 过滤集不符，
   属早期解析错位残留。→ 备份后删除未来行（date > 2026-08-27）。

铁律：先备份 cattle_uk.db 再写；默认 dry-run，需 --apply 才写。
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("fix_uk_data")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"
UK_DB = DATA_DIR / "cattle_uk.db"
BACKUP_TAG_DIR = DATA_DIR / "_backups_cgfix_2026-08-27"

CUTOFF_DATE = "2026-08-27"  # 审计基准日（today）
RETAIL_DIVISOR = 100.0  # pence/kg -> GBP/kg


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
    parser = argparse.ArgumentParser(description="Fix UK retail unit + future slaughter dates")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    if not UK_DB.exists():
        logger.error("uk db not found: %s", UK_DB)
        raise SystemExit(2)

    conn = sqlite3.connect(str(UK_DB))
    try:
        # ── a) 零售价格单位 ──
        retail_before = conn.execute(
            "SELECT MIN(price_gbp_per_kg), MAX(price_gbp_per_kg), COUNT(*) FROM uk_retail_prices"
        ).fetchone()
        logger.info(
            "uk_retail_prices before: min=%.4f max=%.4f count=%d",
            retail_before[0],
            retail_before[1],
            retail_before[2],
        )
        logger.info("fix a): price_gbp_per_kg = price_gbp_per_kg / %.0f (pence->GBP)", RETAIL_DIVISOR)

        # ── b) 未来屠宰行 ──
        future_count = conn.execute("SELECT COUNT(*) FROM uk_slaughterings WHERE date > ?", (CUTOFF_DATE,)).fetchone()[
            0
        ]
        logger.info("uk_slaughterings future rows (date > %s): %d", CUTOFF_DATE, future_count)

        if dry_run:
            logger.info("[dry-run] would UPDATE %d retail rows (÷%.0f)", retail_before[2], RETAIL_DIVISOR)
            logger.info("[dry-run] would DELETE %d future slaughter rows", future_count)
            logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
            return

        # 备份
        _online_backup(UK_DB, BACKUP_TAG_DIR, "pre_uk_fix")

        # a) 换算零售价
        cur = conn.execute(f"UPDATE uk_retail_prices SET price_gbp_per_kg = price_gbp_per_kg / {RETAIL_DIVISOR}")
        logger.info("updated %d retail price rows", cur.rowcount)

        # b) 删除未来屠宰行
        cur2 = conn.execute("DELETE FROM uk_slaughterings WHERE date > ?", (CUTOFF_DATE,))
        logger.info("deleted %d future slaughter rows", cur2.rowcount)
        conn.commit()

        # ── 验证 ──
        retail_after = conn.execute(
            "SELECT MIN(price_gbp_per_kg), MAX(price_gbp_per_kg), COUNT(*) FROM uk_retail_prices"
        ).fetchone()
        future_after = conn.execute("SELECT COUNT(*) FROM uk_slaughterings WHERE date > ?", (CUTOFF_DATE,)).fetchone()[
            0
        ]
        slaughter_total = conn.execute("SELECT COUNT(*) FROM uk_slaughterings").fetchone()[0]
        logger.info(
            "uk_retail_prices after: min=%.4f max=%.4f count=%d", retail_after[0], retail_after[1], retail_after[2]
        )
        logger.info("uk_slaughterings after: total=%d future=%d", slaughter_total, future_after)

        ok = True
        if future_after != 0:
            logger.error("VERIFY FAILED: %d future rows remain", future_after)
            ok = False
        if retail_after[1] > 200 or retail_after[0] <= 0:
            logger.error("VERIFY FAILED: retail price range still implausible %r", retail_after)
            ok = False
        if not ok:
            raise SystemExit(1)
        logger.info("VERIFY OK: UK data fixed (retail ÷100, future rows deleted)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
