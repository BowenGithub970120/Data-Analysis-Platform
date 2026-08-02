"""
为 cattle_argentina / cattle_brazil / cattle_usa / cattle_australia
各表新增 period_norm 列并回填历史数据。

period_norm 将各种非标准文本日期格式转为 YYYY-MM，解决 query_table
中 date_range 字符串比较失败的问题。

Argentina: DD-mon-YY  → YYYY-MM
Brazil:    Nº trimestre YYYY  → YYYY-MM (季末月)
USA dairy: timeperiod_id + year  → YYYY-MM
Australia: YYYY-QN → YYYY-MM (季末月, freq='Quarterly')

用法：
    python backend/scripts/migrate_period_norm.py [--db-key argentina|brazil|usa|australia|all]

默认 --db-key all，逐库迁移所有 4 个 DB。
"""

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

ADD_COLUMN_SQL = 'ALTER TABLE "{table}" ADD COLUMN period_norm TEXT'


def _column_exists(conn: sqlite3.Connection, table: str, col: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info('{table}')").fetchall()
    return any(r[1] == col for r in rows)


def _db_paths(project_root: Path) -> dict[str, str]:
    data_dir = project_root / "data" / "cattle_global"
    return {
        "australia": str(data_dir / "cattle_australia.db"),
        "argentina": str(data_dir / "cattle_argentina.db"),
        "brazil": str(data_dir / "cattle_brazil.db"),
        "usa": str(data_dir / "cattle_usa.db"),
    }


# ━━━ Argentine — DD-mon-YY → YYYY-MM ━━━
_AR_BACKFILL = """
UPDATE "{table}" SET period_norm =
  printf('20%02d-%02d',
    CAST(substr("date", -2) AS INTEGER),
    CASE lower(substr("date", 4, 3))
      WHEN 'ene' THEN 1  WHEN 'jan' THEN 1  WHEN 'feb' THEN 2
      WHEN 'mar' THEN 3  WHEN 'abr' THEN 4  WHEN 'apr' THEN 4
      WHEN 'may' THEN 5  WHEN 'jun' THEN 6  WHEN 'jul' THEN 7
      WHEN 'ago' THEN 8  WHEN 'aug' THEN 8  WHEN 'sep' THEN 9
      WHEN 'oct' THEN 10 WHEN 'nov' THEN 11
      WHEN 'dic' THEN 12 WHEN 'dec' THEN 12
    END
  )
WHERE period_norm IS NULL AND "date" IS NOT NULL AND length("date") >= 9
"""

# ━━━ Brazil — Nº trimestre YYYY → YYYY-MM (季末月) ━━━
_BR_BACKFILL = """
UPDATE "{table}" SET period_norm =
  CASE
    WHEN period GLOB '[1-4]º trimestre [12][0-9][0-9][0-9]' THEN
      printf('%s-%02d', substr(period, -4),
             CAST(substr(period, 1, 1) AS INTEGER) * 3)
    WHEN period GLOB '[1-4] trimestre [12][0-9][0-9][0-9]' THEN
      printf('%s-%02d', substr(period, -4),
             CAST(substr(period, 1, 1) AS INTEGER) * 3)
    WHEN period GLOB '[12][0-9][0-9][0-9]-Q[1-4]' THEN
      printf('%s-%02d', substr(period, 1, 4),
             CAST(substr(period, 7, 1) AS INTEGER) * 3)
  END
WHERE period_norm IS NULL AND period IS NOT NULL
"""

# ━━━ USA dairy milk_prod / milk_supply / product_supply ━━━
_US_DAIRY_QUARTER_BACKFILL = """
UPDATE "{table}" SET period_norm =
  CASE
    WHEN timeperiod_id IN ('1','2','3','4','5','6','7','8','9','10','11','12') THEN
      printf('%s-%02d', year, CAST(timeperiod_id AS INTEGER))
    WHEN timeperiod_id = '13' THEN printf('%s-03', year)
    WHEN timeperiod_id = '14' THEN printf('%s-06', year)
    WHEN timeperiod_id = '15' THEN printf('%s-09', year)
    WHEN timeperiod_id = '16' THEN printf('%s-12', year)
    WHEN upper(period) = 'JAN-MAR' THEN printf('%s-03', year)
    WHEN upper(period) = 'APR-JUN' THEN printf('%s-06', year)
    WHEN upper(period) = 'JUL-SEP' THEN printf('%s-09', year)
    WHEN upper(period) = 'OCT-DEC' THEN printf('%s-12', year)
    WHEN upper(period) = 'ANNUAL'  THEN printf('%s-12', year)
  END
WHERE period_norm IS NULL AND year IS NOT NULL
"""

# ━━━ USA dairy_situation — English month name → YYYY-MM ━━━
_US_SITUATION_BACKFILL = """
UPDATE "{table}" SET period_norm =
  CASE upper(period)
    WHEN 'JANUARY'   THEN printf('%s-01', year)
    WHEN 'FEBRUARY'  THEN printf('%s-02', year)
    WHEN 'MARCH'     THEN printf('%s-03', year)
    WHEN 'APRIL'     THEN printf('%s-04', year)
    WHEN 'MAY'       THEN printf('%s-05', year)
    WHEN 'JUNE'      THEN printf('%s-06', year)
    WHEN 'JULY'      THEN printf('%s-07', year)
    WHEN 'AUGUST'    THEN printf('%s-08', year)
    WHEN 'SEPTEMBER' THEN printf('%s-09', year)
    WHEN 'OCTOBER'   THEN printf('%s-10', year)
    WHEN 'NOVEMBER'  THEN printf('%s-11', year)
    WHEN 'DECEMBER'  THEN printf('%s-12', year)
    WHEN 'ANNUAL'    THEN printf('%s-12', year)
  END
WHERE period_norm IS NULL AND year IS NOT NULL AND period IS NOT NULL
"""

# ━━━ Australia — YYYY-QN → YYYY-MM (freq='Quarterly') ━━━
_AU_BACKFILL = """
UPDATE "{table}" SET period_norm = CASE
    WHEN freq = 'Quarterly' THEN
        substr(period, 1, 4) || '-' ||
        printf('%02d', CAST(substr(period, 7, 1) AS INTEGER) * 3)
    ELSE period
END
WHERE period_norm IS NULL
"""

_VERIFY_SQL = """
SELECT COUNT(*) AS total,
       COUNT(period_norm) AS filled
FROM "{table}"
"""

# ━━━ Table configs per DB key ━━━
TABLE_CONFIGS: dict[str, list[tuple[str, str]]] = {
    "argentina": [
        ("ipcva_precios_gancho", _AR_BACKFILL),
        ("ipcva_precios_pie", _AR_BACKFILL),
    ],
    "brazil": [
        ("ibge_slaughter_monthly", _BR_BACKFILL),
    ],
    "usa": [
        ("usda_dairy_milk_prod", _US_DAIRY_QUARTER_BACKFILL),
        ("usda_dairy_milk_supply", _US_DAIRY_QUARTER_BACKFILL),
        ("usda_dairy_product_supply", _US_DAIRY_QUARTER_BACKFILL),
        ("usda_dairy_situation", _US_SITUATION_BACKFILL),
    ],
    "australia": [
        ("aus_slaughter_v2", _AU_BACKFILL),
        ("aus_meat_prod_v2", _AU_BACKFILL),
        ("aus_export_price_idx", _AU_BACKFILL),
    ],
}


def migrate_db(db_path: str, tables: list[tuple[str, str]]) -> dict:
    conn = sqlite3.connect(db_path)
    stats = {}
    try:
        for table, backfill_sql in tables:
            if not _column_exists(conn, table, "period_norm"):
                conn.execute(ADD_COLUMN_SQL.format(table=table))
                conn.commit()
                logger.info("[%s] 已添加 period_norm 列", table)
            else:
                logger.info("[%s] period_norm 列已存在，跳过 DDL", table)

            cur = conn.execute(backfill_sql.format(table=table))
            conn.commit()
            logger.info("[%s] 回填 %s 行", table, cur.rowcount)

            row = conn.execute(_VERIFY_SQL.format(table=table)).fetchone()
            stats[table] = {"total": row[0], "filled": row[1]}
            pct = (row[1] / row[0] * 100) if row[0] > 0 else 100.0
            logger.info("[%s] total=%s filled=%s (%.1f%%)", table, row[0], row[1], pct)
    finally:
        conn.close()
    return stats


def main():
    parser = argparse.ArgumentParser(description="Migrate period_norm column across DBs")
    parser.add_argument(
        "--db-key",
        default="all",
        choices=["all", "argentina", "brazil", "usa", "australia"],
        help="Which DB to migrate (default: all)",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="Override DB path (single-DB mode only)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    project_root = Path(__file__).resolve().parent.parent  # backend/
    # DBs are at project_root.parent / data / cattle_global
    data_root = project_root.parent
    db_paths = _db_paths(data_root)

    keys = list(TABLE_CONFIGS.keys()) if args.db_key == "all" else [args.db_key]

    all_ok = True
    for key in keys:
        db_path = args.db_path if args.db_path else db_paths.get(key)
        if db_path is None or not Path(db_path).exists():
            logger.error("DB %s (%s) not found, skipping", key, db_path)
            all_ok = False
            continue

        logger.info("=== 迁移 %s (%s) ===", key, db_path)
        stats = migrate_db(db_path, TABLE_CONFIGS[key])

        for table, s in stats.items():
            if s["total"] > 0 and s["filled"] != s["total"]:
                logger.warning(
                    "[%s] 填充率 %d/%d (%.1f%%), 非 100%%！",
                    table,
                    s["filled"],
                    s["total"],
                    s["filled"] / s["total"] * 100,
                )
                all_ok = False

    if all_ok:
        logger.info("全部迁移成功")
    else:
        logger.warning("部分表填充率 < 100%，请检查")
        sys.exit(1)


if __name__ == "__main__":
    main()
