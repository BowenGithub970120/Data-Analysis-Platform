"""
为 Australia ABS 三张表新增 period_norm 列并回填历史数据。

period_norm 将 YYYY-QN 格式转为 YYYY-MM（季度末月），
解决 query_table 中 date_range 字符串比较失败的问题。

Q1→03 / Q2→06 / Q3→09 / Q4→12

用法：
    python backend/scripts/migrate_period_norm.py [--db-path <path>]

默认操作 data/cattle_global/cattle_australia.db。
"""

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

TABLES = [
    "aus_slaughter_v2",
    "aus_meat_prod_v2",
    "aus_export_price_idx",
]

ADD_COLUMN_SQL = 'ALTER TABLE "{table}" ADD COLUMN period_norm TEXT'

BACKFILL_SQL = """
UPDATE "{table}" SET period_norm = CASE
    WHEN freq = 'Quarterly' THEN
        substr(period, 1, 4) || '-' ||
        printf('%02d', CAST(substr(period, 7, 1) AS INTEGER) * 3)
    ELSE period
END
WHERE period_norm IS NULL
"""

VERIFY_SQL = """
SELECT COUNT(*) AS total,
       COUNT(period_norm) AS filled,
       SUM(CASE WHEN freq='Quarterly' THEN 1 ELSE 0 END) AS q_total,
       SUM(CASE WHEN freq='Quarterly' AND period_norm LIKE '%-%' AND period_norm != period THEN 1 ELSE 0 END) AS q_converted
FROM "{table}"
"""


def _column_exists(conn: sqlite3.Connection, table: str, col: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info('{table}')").fetchall()
    return any(r[1] == col for r in rows)


def migrate(db_path: str) -> dict:
    conn = sqlite3.connect(db_path)
    stats = {}

    try:
        for table in TABLES:
            if not _column_exists(conn, table, "period_norm"):
                conn.execute(ADD_COLUMN_SQL.format(table=table))
                conn.commit()
                logger.info("[%s] 已添加 period_norm 列", table)
            else:
                logger.info("[%s] period_norm 列已存在，跳过 DDL", table)

            cur = conn.execute(BACKFILL_SQL.format(table=table))
            conn.commit()
            updated = cur.rowcount
            logger.info("[%s] 回填 %s 行", table, updated)

            row = conn.execute(VERIFY_SQL.format(table=table)).fetchone()
            stats[table] = {"total": row[0], "filled": row[1], "q_filled": row[2]}
            logger.info("[%s] total=%s filled=%s q_filled=%s", table, *row)

    finally:
        conn.close()

    return stats


def main():
    parser = argparse.ArgumentParser(description="Migrate period_norm column")
    parser.add_argument(
        "--db-path",
        default=None,
        help="Path to cattle_australia.db (default: auto-locate)",
    )
    args = parser.parse_args()

    if args.db_path:
        db_path = args.db_path
    else:
        project_root = Path(__file__).resolve().parent.parent
        candidates = [
            project_root / "data" / "cattle_global" / "cattle_australia.db",
            project_root / ".." / "data" / "cattle_global" / "cattle_australia.db",
        ]
        db_path = None
        for c in candidates:
            if c.exists():
                db_path = str(c)
                break
        if db_path is None:
            logger.error("找不到 cattle_australia.db，请用 --db-path 指定路径")
            sys.exit(1)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    stats = migrate(db_path)

    all_ok = all(s["filled"] == s["total"] for s in stats.values())
    if all_ok:
        logger.info("迁移成功，所有行已回填")
    else:
        logger.warning("部分行未回填，请检查")


if __name__ == "__main__":
    main()
