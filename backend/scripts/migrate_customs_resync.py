"""
迁移脚本：清掉 customs 旧数据 + 重同步（4 段结构支持）。

运行方式：
    python -m backend.scripts.migrate_customs_resync

行为：
    1. 重建 market_import_monthly 表：旧 UNIQUE 约束不含 trade_mode，需要 drop 旧表后用新 schema 重建。
       旧表中 mofcom/huiyi 行先导出到内存，customs 行已废弃（按 4 段结构重写）。
    2. 重新调用 sync_market_insight_excel_to_sqlite，让新解析逻辑把所有 customs 列
       按 product/trade_mode/province 3 类维度重新写入。
    3. 打印每类维度的样本行数与前 5 条示例。
"""

from __future__ import annotations

import logging
import sqlite3
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (  # noqa: E402
    _LONG_TABLE_DDL,
    _get_market_insight_db_path,
    get_market_insight_source_config_public,
    sync_market_insight_excel_to_sqlite,
)


def main() -> int:
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        logger.info(f"[ERR] DB 不存在: {db_path}")
        return 1
    logger.info(f"[INFO] DB: {db_path}")

    src = get_market_insight_source_config_public()
    excel_path = src.get("excel_path") or ""
    if not excel_path or not Path(excel_path).exists():
        logger.info(f"[ERR] Excel 路径无效: {excel_path!r}")
        return 1
    logger.info(f"[INFO] Excel: {excel_path}")

    # 1. 重建表：保留 mofcom/huiyi，丢掉 customs（按 4 段结构重写）
    with sqlite3.connect(db_path, timeout=30) as conn:
        # 检查旧表结构是否有 trade_mode 列
        cols = {row[1] for row in conn.execute("PRAGMA table_info(market_import_monthly)").fetchall()}
        has_trade_mode = "trade_mode" in cols
        logger.info(f"[INFO] 旧表是否含 trade_mode 列: {has_trade_mode}")

        # 备份 mofcom/huiyi 行
        keep_sources = ("mofcom", "huiyi")
        kept_rows: list[tuple] = []
        if has_trade_mode:
            kept_rows = conn.execute(
                """SELECT date, source, product_category, metric_name, caliber, trade_mode,
                          region_name, region_scope, value, unit, field_name
                   FROM market_import_monthly WHERE source IN (?, ?)""",
                keep_sources,
            ).fetchall()
        else:
            kept_rows = conn.execute(
                """SELECT date, source, product_category, metric_name, caliber,
                          '' AS trade_mode,
                          region_name, region_scope, value, unit, field_name
                   FROM market_import_monthly WHERE source IN (?, ?)""",
                keep_sources,
            ).fetchall()
        logger.info(f"[STEP] 保留 mofcom/huiyi 行: {len(kept_rows)}")

        # Drop 旧表 + 用新 DDL 重建
        conn.execute("DROP TABLE IF EXISTS market_import_monthly")
        conn.executescript(_LONG_TABLE_DDL)
        logger.info("[STEP] 已 DROP + 重建 market_import_monthly (含 trade_mode 字段)")

        # 写回 mofcom/huiyi
        if kept_rows:
            conn.executemany(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, trade_mode,
                 region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                kept_rows,
            )
        conn.commit()
        logger.info(f"[STEP] 已写回 mofcom/huiyi: {len(kept_rows)} 行")

    # 2. 重新同步（customs 用新解析逻辑）
    logger.info("[STEP] 重新 sync …")
    result = sync_market_insight_excel_to_sqlite(Path(excel_path))
    logger.info(f"[STEP] 同步完成: {result.get('synced_rows', {})}")

    # 3. 验证：按 4 类维度统计
    with sqlite3.connect(db_path, timeout=30) as conn:
        logger.info("\n[VERIFY] customs region_scope × metric 分布:")
        for row in conn.execute(
            """
            SELECT region_scope, metric_name, COUNT(*) AS n
            FROM market_import_monthly
            WHERE source='customs'
            GROUP BY region_scope, metric_name
            ORDER BY region_scope, metric_name
            """
        ).fetchall():
            logger.info(f"  {row[0]:<10} {row[1]:<6} {row[2]} 行")

        logger.info("\n[VERIFY] 8 位 HS × 贸易方式 组合（4 段 trade_mode）:")
        for row in conn.execute(
            """
            SELECT product_category, trade_mode, metric_name, COUNT(*) AS n
            FROM market_import_monthly
            WHERE source='customs' AND region_scope='product' AND trade_mode != ''
            GROUP BY product_category, trade_mode, metric_name
            ORDER BY product_category, trade_mode
            """
        ).fetchall()[:30]:
            logger.info(f"  {row[0]} | {row[1]:<22} {row[2]:<6} {row[3]} 行")

        logger.info("\n[VERIFY] 分省份（鲜或冷的去骨牛肉, 进口数量, 2024-12）:")
        for row in conn.execute(
            """
            SELECT date, region_name, value, unit
            FROM market_import_monthly
            WHERE source='customs'
              AND region_scope='province'
              AND product_category = '鲜或冷的去骨牛肉（02013000）'
              AND metric_name = '进口数量'
              AND date = '2024-12-01'
            ORDER BY value DESC
            """
        ).fetchall():
            logger.info(f"  {row[0]} | {row[1]:<10} {row[2]:>15.2f} {row[3]}")

    logger.info("\n[DONE] customs 4 段重同步完成")

    # 4. 导出每类样本行供后续对照
    import csv

    # ROOT 指向 backend/，sample 写到 project root 的 database/data/market_insight_samples/（运行时目录，非数据库）
    project_root = ROOT.parent
    samples_dir = project_root / "database" / "data" / "market_insight_samples"
    samples_dir.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path, timeout=30) as conn:
        # 1) 全品类总量
        with open(samples_dir / "customs_total_qty.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "product_category", "metric_name", "trade_mode", "region_name", "value", "unit"])
            for row in conn.execute(
                """
                SELECT date, product_category, metric_name, trade_mode, region_name, value, unit
                FROM market_import_monthly
                WHERE source='customs' AND region_scope='product' AND trade_mode=''
                  AND metric_name='进口数量'
                ORDER BY date, product_category
                """
            ).fetchall():
                w.writerow(row)
        # 2) 分贸易方式
        with open(samples_dir / "customs_trade_mode.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "product_category", "metric_name", "trade_mode", "region_name", "value", "unit"])
            for row in conn.execute(
                """
                SELECT date, product_category, metric_name, trade_mode, region_name, value, unit
                FROM market_import_monthly
                WHERE source='customs' AND region_scope='product' AND trade_mode != ''
                ORDER BY date, product_category, trade_mode
                """
            ).fetchall():
                w.writerow(row)
        # 3) 大类进口金额
        with open(samples_dir / "customs_category_amt.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "product_category", "metric_name", "region_name", "value", "unit"])
            for row in conn.execute(
                """
                SELECT date, product_category, metric_name, region_name, value, unit
                FROM market_import_monthly
                WHERE source='customs' AND region_scope='product' AND trade_mode=''
                  AND metric_name='进口金额'
                ORDER BY date, product_category
                """
            ).fetchall():
                w.writerow(row)
        # 4) 分省份
        with open(samples_dir / "customs_province.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "product_category", "metric_name", "region_name", "value", "unit"])
            for row in conn.execute(
                """
                SELECT date, product_category, metric_name, region_name, value, unit
                FROM market_import_monthly
                WHERE source='customs' AND region_scope='province'
                ORDER BY date, product_category, metric_name, region_name
                """
            ).fetchall():
                w.writerow(row)
    logger.info(f"[STEP] 样本已导出到 {samples_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
