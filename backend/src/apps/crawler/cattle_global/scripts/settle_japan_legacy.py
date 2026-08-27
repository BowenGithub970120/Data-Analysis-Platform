"""japan_estat 存量数据收尾脚本（审计 #3/#10 收尾版）。

背景：
- japan_estat_production 存量 22874 行 production_kg = head_count×400 合成值
  冒充原始统计（ratio 恒 400）。
- japan_estat_trade 的 Comtrade USD 值存入 value_jpy 列（货币语义错置）。

2026-08-27 政策收紧（数据真实性红线）：
- `production_kg_derived` 派生列已**整体删除**（代码不再创建/写入，存量列由
  数据清理删除）。本脚本**不再**做 "production_kg → production_kg_derived" 迁移。
- production_kg 仅存官方真实值；存量合成值（production_kg IS NOT NULL AND
  head_count > 0，ratio≈400 的旧 ×400 值）应置 NULL，等待真实 e-Stat 数据接入。

本脚本仅保留无害清理：
1. 备份 cattle_japan.db。
2. 调用 `japan_estat._ensure_estat_schema(conn)`（幂等）—— 只做
   japan_estat_trade.value_jpy → value_usd 更名。
3. 清理存量合成 production_kg：`production_kg = NULL WHERE production_kg IS NOT NULL AND head_count > 0`。
4. 验证：production_kg 无合成残留、value_usd 值不变。

铁律：先备份、默认 dry-run、需 --apply 才写。不改 japan_estat.py 代码。
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("settle_japan_legacy")

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent.parent.parent.parent.parent.parent
DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"
DB = DATA_DIR / "cattle_japan.db"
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
    parser = argparse.ArgumentParser(description="japan_estat 存量收尾（value_usd 更名 + 合成 production_kg 置 NULL）")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认 dry-run）")
    args = parser.parse_args()
    dry_run = not args.apply

    conn = sqlite3.connect(str(DB))
    try:
        cur = conn.cursor()
        prod_cols = {r[1] for r in cur.execute("PRAGMA table_info(japan_estat_production)").fetchall()}
        trade_cols = {r[1] for r in cur.execute("PRAGMA table_info(japan_estat_trade)").fetchall()}
        has_value_usd = "value_usd" in trade_cols
        has_value_jpy = "value_jpy" in trade_cols
        # 存量合成残留：production_kg 非空且 head_count>0（ratio≈400 的旧 ×400 值）
        prod_synthetic = cur.execute(
            "SELECT COUNT(*) FROM japan_estat_production WHERE production_kg IS NOT NULL AND head_count > 0"
        ).fetchone()[0]
        # derived 列不应存在（已删除）；若仍存在则提示（数据清理负责删除）
        has_derived = "production_kg_derived" in prod_cols
        logger.info(
            "japan: trade_has_value_usd=%s trade_has_value_jpy=%s prod_synthetic_nonnull=%d has_derived_col=%s",
            has_value_usd,
            has_value_jpy,
            prod_synthetic,
            has_derived,
        )

        if dry_run:
            logger.info("[dry-run] would:")
            if has_value_jpy and not has_value_usd:
                logger.info("  - call _ensure_estat_schema(): RENAME japan_estat_trade.value_jpy -> value_usd")
            if prod_synthetic > 0:
                logger.info(
                    "  - UPDATE japan_estat_production SET production_kg=NULL WHERE production_kg IS NOT NULL AND head_count>0 (%d rows)",
                    prod_synthetic,
                )
            logger.info("[dry-run] 完成，未做任何写入。使用 --apply 执行。")
            return

        _online_backup(DB, BACKUP_TAG_DIR, "pre_japan_legacy_settle")

        # 记录 trade 迁移前值（id→value），供迁移后比对
        trade_before = {}
        if has_value_jpy:
            for row in cur.execute("SELECT id, value_jpy FROM japan_estat_trade").fetchall():
                trade_before[row[0]] = row[1]

        # 调用幂等迁移（代码侧已有 worker 维护；此处只执行 value_jpy → value_usd）
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.japan_estat import (
            _ensure_estat_schema,
        )

        _ensure_estat_schema(conn)
        conn.commit()
        logger.info("called _ensure_estat_schema()")

        # 清理存量合成 production_kg（×400 估算值置 NULL；不触碰任何 derived 列）
        cur.execute(
            "UPDATE japan_estat_production SET production_kg = NULL WHERE production_kg IS NOT NULL AND head_count > 0"
        )
        cleaned = cur.rowcount
        conn.commit()
        logger.info("cleaned %d synthetic production_kg rows (set NULL)", cleaned)

        # ── 验证 ──
        prod_synthetic_after = cur.execute(
            "SELECT COUNT(*) FROM japan_estat_production WHERE production_kg IS NOT NULL AND head_count > 0"
        ).fetchone()[0]

        trade_cols2 = {r[1] for r in cur.execute("PRAGMA table_info(japan_estat_trade)").fetchall()}
        value_usd_ok = True
        if "value_usd" in trade_cols2:
            mismatches = 0
            for row in cur.execute("SELECT id, value_usd FROM japan_estat_trade").fetchall():
                if trade_before.get(row[0]) != row[1]:
                    mismatches += 1
                    break
            value_usd_ok = mismatches == 0
        logger.info(
            "verify: prod_synthetic_remaining=%d trade_has_value_usd=%s value_usd_unchanged=%s",
            prod_synthetic_after,
            "value_usd" in trade_cols2,
            value_usd_ok,
        )
        ok = prod_synthetic_after == 0 and "value_usd" in trade_cols2 and value_usd_ok
        if not ok:
            logger.error("VERIFY FAILED")
            raise SystemExit(1)
        logger.info("VERIFY OK: japan legacy settled (value_usd rename + synthetic production_kg cleared)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
