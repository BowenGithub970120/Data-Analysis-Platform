"""
cattle_global 数据库第二轮修复脚本
处理：重复表删除、列名清理、空表删除、旧表删除
"""
import os
import shutil
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(BASE_DIR, f"_backup_{datetime.now().strftime('%Y%m%d_%H%M')}")

def backup_db(db_path):
    """创建数据库备份"""
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
    backup_path = os.path.join(BACKUP_DIR, os.path.basename(db_path))
    shutil.copy2(db_path, backup_path)
    print(f"  Backup: {os.path.basename(db_path)} -> {backup_path}")

def drop_tables(db_path, table_names):
    """删除指定的表"""
    conn = sqlite3.connect(db_path)
    for t in table_names:
        try:
            conn.execute(f'DROP TABLE IF EXISTS "{t}"')
            print(f"  DROPPED: {os.path.basename(db_path)}.{t}")
        except Exception as e:
            print(f"  FAILED: {os.path.basename(db_path)}.{t} - {e}")
    conn.commit()
    conn.close()

def rename_columns(db_path, table_name, renames):
    """重命名列（SQLite不支持直接RENAME COLUMN for old versions，用重建表方式）"""
    conn = sqlite3.connect(db_path)
    # Get current columns
    cols = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    col_names = [c[1] for c in cols]
    
    # Build new column names
    new_names = []
    changed = False
    for c in col_names:
        if c in renames:
            new_names.append(renames[c])
            changed = True
        else:
            new_names.append(c)
    
    if not changed:
        conn.close()
        return False
    
    # Create new table with renamed columns
    temp_table = f"_tmp_{table_name}"
    
    # Build CREATE TABLE for new table
    col_defs = []
    for orig_col, new_name in zip(cols, new_names, strict=False):
        col_type = orig_col[2]
        not_null = "NOT NULL" if orig_col[3] else ""
        default = f"DEFAULT {orig_col[4]}" if orig_col[4] is not None else ""
        pk = "PRIMARY KEY" if orig_col[5] else ""
        col_def = f'"{new_name}" {col_type} {not_null} {default} {pk}'.strip()
        col_defs.append(col_def)
    
    conn.execute(f'CREATE TABLE "{temp_table}" ({", ".join(col_defs)})')
    
    # Copy data
    old_cols_q = ", ".join(f'"{c}"' for c in col_names)
    new_cols_q = ", ".join(f'"{c}"' for c in new_names)
    conn.execute(f'INSERT INTO "{temp_table}" ({new_cols_q}) SELECT {old_cols_q} FROM "{table_name}"')
    
    # Swap tables
    conn.execute(f'DROP TABLE "{table_name}"')
    conn.execute(f'ALTER TABLE "{temp_table}" RENAME TO "{table_name}"')
    
    conn.commit()
    conn.close()
    return True

# ============================================================
# Phase 1: 删除重复表（cattle_argentina.db）
# ============================================================
print("=" * 60)
print("Phase 1: 删除重复表 (cattle_argentina.db)")
print("=" * 60)

argentina_db = os.path.join(BASE_DIR, "cattle_argentina.db")
backup_db(argentina_db)

# 4对完全重复的表 - 保留 magyp_* 组，删除 cattle_* / industry_* 组
# 原因：argentina_collector.py 的 _TABLES 声明的是 magyp_* 
duplicate_tables = [
    "cattle_indicators",
    "cattle_price",
    "cattle_slaughter",
    "industry_indicators",
]
drop_tables(argentina_db, duplicate_tables)

# ============================================================
# Phase 2: 清理列名 (cattle_argentina.db)
# ============================================================
print("\n" + "=" * 60)
print("Phase 2: 清理列名")
print("=" * 60)

# ipcva_production: 清理 &nbsp; 残留的列名
renames = {
    "nbsp_variación_produccion_nbsp": "variacion_produccion",
    "nbsp_participación_de_cada_categoria_sobre_el_total_nbsp": "participacion_categoria_total",
}
if rename_columns(argentina_db, "ipcva_production", renames):
    print(f"  RENAMED: ipcva_production cols: {renames}")
else:
    print("  SKIP: ipcva_production (no changes needed)")

# ============================================================
# Phase 3: 删除已停更的旧表
# ============================================================
print("\n" + "=" * 60)
print("Phase 3: 删除已停更的旧表")
print("=" * 60)

# 判断标准：数据源仍在但数据远早于最新可用年份
# 或者数据源已404/停止更新

stale_to_delete = {
    "cattle_canada.db": [
        "statcan_grain_supply",      # 1933-1978, 数据源已改为不同格式
        "statcan_farm_operators",    # 仅2016年一次普查数据
        "statcan_household_income",  # 仅2016年一次普查数据
        "statcan_hog_farm_count",    # 2007-2018
        "statcan_frozen_meat_stocks",# 2005-2024 (与imported_meat_stocks类似)
        "statcan_imported_meat_stocks", # 2005-2024
        "statcan_livestock_farm_output", # 1920-2024
    ],
    "cattle_owid.db": [
        "owid_beef_production",   # OWID CSV URL已变，数据到2024
        "owid_cattle_stocks",     # OWID CSV URL已变，数据到2024
        "owid_meat_per_capita",   # 数据到2023
        "owid_meat_total",        # 数据到2024
    ],
    "cattle_climate.db": [
        "amm",                     # 1948-2024 (AMM指数已不再更新?)
        "noi_ext",                 # 1948-2024
        "np",                      # 1948-2024
        "openmeteo_daily_weather", # 1980-2024 (可重新采集)
        "openmeteo_monthly_weather", # 1980-2024 (可重新采集)
        "spei_regional",           # 1901-2022 (可重新采集到2023)
        "us_pdsi_national",        # 1895-2024
        "us_pdsi_state",           # 1895-2024
        "us_precip_state",         # 1895-2024
        "us_temp_state",           # 1895-2024
    ],
    "cattle_europe.db": [
        "euro_fatprot",      # 1960-2024
        "euro_milk_price",   # 1995-2024
    ],
    "cattle_fao.db": [
        "fao_production_crops_livestock",  # 1961-2024 (数据源可访问，但数据集庞大需重新采集)
        "fao_value_of_production",         # 1961-2024
    ],
    "cattle_mla.db": [
        "mla_report2_herd",  # 2015-16~2021-22
    ],
    "cattle_usa.db": [
        "usda_dairy_cheese_per_capita",   # 1995-2024
        "usda_dairy_fat_allocation",      # 2000-2024
        "usda_dairy_fluid_sales",         # 1975-2024
        "usda_dairy_per_capita",          # 1975-2024
        "usda_dairy_soft_products",       # 1975-2024
    ],
    "cattle_brazil.db": [
        "secex_trade",  # 空表
    ],
}

# 同时也要从 argentina_collector.py 和 usa_collector.py 的 _TABLES 中移除对应表名
# 这个后面单独处理

for db_name, tables in stale_to_delete.items():
    db_path = os.path.join(BASE_DIR, db_name)
    if not os.path.exists(db_path):
        print(f"  SKIP: {db_name} (not found)")
        continue
    backup_db(db_path)
    drop_tables(db_path, tables)

# ============================================================
# Phase 4: 验证
# ============================================================
print("\n" + "=" * 60)
print("Phase 4: 验证")
print("=" * 60)

for db_name in sorted(os.listdir(BASE_DIR)):
    if not db_name.endswith('.db') or db_name.startswith('_'):
        continue
    db_path = os.path.join(BASE_DIR, db_name)
    conn = sqlite3.connect(db_path)
    count = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'fetch_state' AND name NOT LIKE '_%'").fetchone()[0]
    conn.close()
    print(f"  {db_name}: {count} tables")

print(f"\nBackup saved to: {BACKUP_DIR}")
print("Done!")
