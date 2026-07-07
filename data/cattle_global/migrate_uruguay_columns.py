"""乌拉圭 INAC 表列名迁移脚本 —— 将 col_X 通用列名重命名为有意义的列名。

背景:
    cattle_uruguay.db 中 14 张表使用 col_0, col_1, col_2... 通用列名。
    原因是外部导入脚本在处理 INAC XLSX 时，空表头单元格被赋值为 col_X。
    实际表头信息存储在数据行的第 3-4 行。

    本脚本使用 ALTER TABLE RENAME COLUMN 将 col_X 重命名为有意义的列名。
    注意: SQLite 3.25.0+ 支持 ALTER TABLE RENAME COLUMN。

    迁移后，旧列名不再存在，但数据保持不变。
    后续 adapter 运行将使用正确的列名创建新表。

用法:
    python data/cattle_global/migrate_uruguay_columns.py
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent / "cattle_uruguay.db"

# 各表的列名映射: { 表名: { 旧列名: 新列名 } }
# 基于对 DB 数据行的分析推断
RENAME_MAP: dict[str, dict[str, str]] = {
    "inac_annual_slaughter_faenaxdpto_1991_al_2000": {
        "col": "year",
        "col_1": "department",
        "col_2": "category",
        "col_3": "dentition",
        "col_4": "head_count",
    },
    "inac_annual_slaughter_faenaxdpto_2001": {
        "col": "year",
        "col_1": "department",
        "col_2": "category",
        "col_3": "dentition",
        "col_4": "head_count",
    },
    "inac_annual_slaughter_faenaxdpto_2002_en_adelante": {
        "col": "year",
        "col_1": "department",
        "col_2": "category",
        "col_3": "dentition",
        "col_4": "head_count",
    },
    "inac_monthly_slaughter_serie_faena": {
        "col": "year",
        "col_1": "month",
        "col_2": "establishment",
        "col_3": "novillos",
        "col_4": "vaquillona",
        "col_5": "vacas",
        "col_6": "terneros",
        "col_7": "toros",
        "col_8": "total",
    },
    "inac_weekly_dressing_dcp3_bdd": {
        "col_0": "start_date",
        "col_1": "end_date",
        "col_2": "week_number",
        "col_3": "year",
        "col_4": "quarter",
        "col_5": "month",
        "col_6": "category",
        "col_7": "establishment",
        "col_8": "head_count",
        "col_9": "live_weight",
        "col_10": "weight_3rd",
        "col_11": "weight_4th",
        "col_12": "yield_3rd",
        "col_13": "yield_4th",
        # col_14 already has a name "instituto_nacional_de_carnes" -> rename to datasource_info
        "instituto_nacional_de_carnes": "datasource_info",
    },
    "inac_monthly_weights_bovinos": {
        "col": "year",
        "col_1": "month",
        "col_2": "category",
        "col_3": "live_weight_kg",
        "col_4": "hook_weight_kg",
        "col_5": "yield_pct",
    },
    "inac_weekly_slaughter_bovinos": {
        "col_0": "start_date",
        "col_1": "end_date",
        "col_2": "novillos",
        "col_3": "vacas",
        "col_4": "vaquillonas",
        "col_5": "terneros",
        "col_6": "toros",
        "col_7": "total",
    },
    "inac_weekly_slaughter_ovinos": {
        "col_0": "start_date",
        "col_1": "end_date",
        "col_2": "borregos",
        "col_3": "capones",
        "col_4": "carneros",
        "col_5": "corderos",
        "col_6": "ovejas",
        "col_7": "total",
    },
    "inac_weekly_dressing_grafico": {
        "tabla_dinamica": "row_label",
        "col_1": "value_1",
        "col_2": "value_2",
        "col_3": "value_3",
        "col_4": "value_4",
        "col_5": "value_5",
    },
    # 透视表 (tabla_din_mica) —— 列名是动态年份，保持 col_X 但添加注释
    # 这些表的列代表不同年份或指标，无法预定义
    "inac_annual_slaughter_tabla_din_mica_1": {},  # 透视表: 保持 col_X
    "inac_annual_slaughter_tabla_din_mica_2": {},  # 透视表: 保持 col_X
    "inac_monthly_slaughter_tabla_din_mica_1": {},  # 透视表: 保持 col_X
    "inac_monthly_slaughter_tabla_din_mica_2": {},  # 透视表: 保持 col_X
    "inac_monthly_weights_tabla_din_mica": {},  # 透视表: 保持 col_X
}


def migrate_columns() -> None:
    """执行列名迁移。"""
    if not DB_PATH.exists():
        logger.error("DB not found: %s", DB_PATH)
        return

    # 备份
    backup_path = DB_PATH.with_suffix(".db.bak_uruguay_cols")
    import shutil
    shutil.copy2(str(DB_PATH), str(backup_path))
    logger.info("Backup created: %s", backup_path.name)

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    cur = conn.cursor()

    total_renamed = 0
    skipped_tables = []

    for table_name, col_map in RENAME_MAP.items():
        if not col_map:
            skipped_tables.append(table_name)
            continue

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        if not cur.fetchone():
            logger.warning("Table not found: %s", table_name)
            continue

        # 获取当前列名
        cur.execute(f'PRAGMA table_info("{table_name}")')
        current_cols = {c[1] for c in cur.fetchall()}

        renamed = 0
        for old_name, new_name in col_map.items():
            if old_name not in current_cols:
                logger.debug("  %s: column '%s' not found, skip", table_name, old_name)
                continue
            if new_name in current_cols and new_name != old_name:
                logger.warning("  %s: target column '%s' already exists, skip", table_name, new_name)
                continue
            try:
                conn.execute(
                    f'ALTER TABLE "{table_name}" RENAME COLUMN "{old_name}" TO "{new_name}"'
                )
                renamed += 1
                logger.info("  %s: %s → %s", table_name, old_name, new_name)
            except sqlite3.OperationalError as e:
                logger.warning("  %s: rename %s → %s failed: %s", table_name, old_name, new_name, e)

        conn.commit()
        total_renamed += renamed

    if skipped_tables:
        logger.info("Skipped pivot tables (columns are dynamic year values): %s",
                     ", ".join(skipped_tables))

    logger.info("Done. Total columns renamed: %d", total_renamed)
    conn.close()


if __name__ == "__main__":
    migrate_columns()
