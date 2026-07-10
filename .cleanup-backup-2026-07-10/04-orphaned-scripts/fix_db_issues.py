#!/usr/bin/env python3
"""修复 cattle_global 数据库问题：
1. 删除11张 NOAA PSL 旧气候表
2. 删除10张重复的 usa_dairy_* 表（保留 usda_dairy_*）
3. 修复21张列名被Excel污染的 usda_cattle_* / usda_slaughter_* / usda_livestock_slaughter 表
4. 删除重复的 cattle_nz_1783372596.db
5. 删除空的 cattle_oecd.db
"""

import sqlite3
import os
import shutil
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(BASE, f"_backup_{datetime.now().strftime('%Y%m%d_%H%M')}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. 删除 NOAA PSL 旧气候表 (11张)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CLIMATE_STALE_TABLES = [
    'amo', 'best', 'espi', 'car', 'sahel', 'ipo',
    'ne_brazil_rain', 'nta_sst', 'sw_monsoon', 'atl_tripole', 'eof_pac',
]

def delete_stale_climate_tables():
    """从 cattle_climate.db 删除11张停更的 NOAA PSL 表"""
    db_path = os.path.join(BASE, 'cattle_climate.db')
    if not os.path.exists(db_path):
        print("SKIP: cattle_climate.db not found")
        return
    
    os.makedirs(BACKUP_DIR, exist_ok=True)
    shutil.copy2(db_path, os.path.join(BACKUP_DIR, 'cattle_climate.db'))
    
    conn = sqlite3.connect(db_path)
    deleted = []
    for t in CLIMATE_STALE_TABLES:
        try:
            conn.execute(f'DROP TABLE IF EXISTS "{t}"')
            deleted.append(t)
            print(f"  DROPPED: {t}")
        except Exception as e:
            print(f"  ERROR dropping {t}: {e}")
    conn.commit()
    conn.close()
    print(f"Climate stale tables deleted: {len(deleted)}/{len(CLIMATE_STALE_TABLES)}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. 删除重复的 usa_dairy_* 表 (10张，保留 usda_dairy_*)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DAIRY_TABLES = [
    'usa_dairy_annual', 'usa_dairy_cheese_per_capita', 'usa_dairy_cows_state',
    'usa_dairy_fat_allocation', 'usa_dairy_fluid_sales', 'usa_dairy_milk_prod',
    'usa_dairy_milk_supply', 'usa_dairy_per_capita', 'usa_dairy_product_supply',
    'usa_dairy_situation', 'usa_dairy_soft_products',
]

def delete_duplicate_dairy_tables():
    """从 cattle_usa.db 删除 usa_dairy_* 表（保留 usda_dairy_*）"""
    db_path = os.path.join(BASE, 'cattle_usa.db')
    if not os.path.exists(db_path):
        print("SKIP: cattle_usa.db not found")
        return
    
    os.makedirs(BACKUP_DIR, exist_ok=True)
    shutil.copy2(db_path, os.path.join(BACKUP_DIR, 'cattle_usa.db'))
    
    conn = sqlite3.connect(db_path)
    deleted = []
    for t in DAIRY_TABLES:
        try:
            # 先确认 usda_ 版本存在
            usda_name = t.replace('usa_dairy_', 'usda_dairy_')
            check = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (usda_name,)
            ).fetchone()
            if check:
                conn.execute(f'DROP TABLE IF EXISTS "{t}"')
                deleted.append(t)
                print(f"  DROPPED: {t} (kept {usda_name})")
            else:
                print(f"  SKIP: {t} - {usda_name} not found, cannot verify duplicate")
        except Exception as e:
            print(f"  ERROR dropping {t}: {e}")
    conn.commit()
    conn.close()
    print(f"Dairy duplicate tables deleted: {len(deleted)}/{len(DAIRY_TABLES)}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. 修复列名被污染的21张表
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
POLLUTED_TABLES = [
    # usda_cattle_* (9张)
    'usda_cattle_all_inventory', 'usda_cattle_calf_crop', 'usda_cattle_cows',
    'usda_cattle_heifers', 'usda_cattle_inshipments', 'usda_cattle_inventory',
    'usda_cattle_marketings', 'usda_cattle_operations', 'usda_cattle_steers',
    # usda_slaughter_* (11张)
    'usda_slaughter_avg_dressed_weight', 'usda_slaughter_avg_live_weight',
    'usda_slaughter_calves_commercial', 'usda_slaughter_cattle_commercial',
    'usda_slaughter_cattle_fi', 'usda_slaughter_hogs_fi',
    'usda_slaughter_pct_change', 'usda_slaughter_red_meat_comm',
    'usda_slaughter_red_meat_prod', 'usda_slaughter_red_meat_prod_state',
    'usda_slaughter_sheep_fi',
    # usda_livestock_slaughter (1张)
    'usda_livestock_slaughter',
]

# 正确的列名：table_id, row_type, value, row_hash
CORRECT_COLS = ['table_id', 'row_type', 'value', 'row_hash']

def fix_polluted_columns():
    """修复列名被Excel第一行数据污染的21张表"""
    db_path = os.path.join(BASE, 'cattle_usa.db')
    if not os.path.exists(db_path):
        print("SKIP: cattle_usa.db not found")
        return
    
    # 备份已在上面做过
    conn = sqlite3.connect(db_path)
    fixed = []
    
    for table in POLLUTED_TABLES:
        try:
            # 检查表是否存在
            check = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table,)
            ).fetchone()
            if not check:
                print(f"  SKIP: {table} not found")
                continue
            
            # 获取当前列名
            cols = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
            old_names = [c[1] for c in cols]
            
            # 确认是污染的表（检查列名是否符合污染模式）
            if old_names[0].isdigit() and len(old_names) == 4:
                print(f"  FIXING: {table} - old cols: {old_names} -> {CORRECT_COLS}")
                
                # 重命名列（SQLite不支持直接RENAME COLUMN到新名，用重建方式）
                # 1. 创建新表
                conn.execute(f'''
                    CREATE TABLE "{table}_fixed" (
                        table_id TEXT,
                        row_type TEXT,
                        value TEXT,
                        row_hash TEXT UNIQUE
                    )
                ''')
                
                # 2. 复制数据
                conn.execute(f'''
                    INSERT INTO "{table}_fixed" (table_id, row_type, value, row_hash)
                    SELECT "{old_names[0]}", "{old_names[1]}", "{old_names[2]}", "{old_names[3]}"
                    FROM "{table}"
                ''')
                
                # 3. 删旧表
                conn.execute(f'DROP TABLE "{table}"')
                
                # 4. 重命名新表
                conn.execute(f'ALTER TABLE "{table}_fixed" RENAME TO "{table}"')
                
                fixed.append(table)
            else:
                print(f"  SKIP: {table} - columns don't match pollution pattern: {old_names}")
                
        except Exception as e:
            print(f"  ERROR fixing {table}: {e}")
    
    conn.commit()
    conn.close()
    print(f"Polluted columns fixed: {len(fixed)}/{len(POLLUTED_TABLES)}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. 删除重复数据库
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def delete_duplicate_databases():
    """删除重复/空数据库"""
    results = []
    
    # 4a. cattle_nz_1783372596.db - 与 cattle_new_zealand.db 重复
    nz_dup = os.path.join(BASE, 'cattle_nz_1783372596.db')
    nz_main = os.path.join(BASE, 'cattle_new_zealand.db')
    if os.path.exists(nz_dup) and os.path.exists(nz_main):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        shutil.copy2(nz_dup, os.path.join(BACKUP_DIR, 'cattle_nz_1783372596.db'))
        os.remove(nz_dup)
        print(f"  DELETED: cattle_nz_1783372596.db (duplicate of cattle_new_zealand.db)")
        results.append('cattle_nz_1783372596.db')
    
    # 4b. cattle_oecd.db - 空库
    oecd = os.path.join(BASE, 'cattle_oecd.db')
    if os.path.exists(oecd):
        conn = sqlite3.connect(oecd)
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        all_empty = True
        for t in tables:
            rc = conn.execute(f'SELECT COUNT(*) FROM "{t[0]}"').fetchone()[0]
            if rc > 0:
                all_empty = False
                break
        conn.close()
        
        if all_empty:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            shutil.copy2(oecd, os.path.join(BACKUP_DIR, 'cattle_oecd.db'))
            os.remove(oecd)
            print(f"  DELETED: cattle_oecd.db (empty database)")
            results.append('cattle_oecd.db')
        else:
            print(f"  SKIP: cattle_oecd.db has data, not deleting")
    
    print(f"Duplicate/empty databases deleted: {len(results)}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. 验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def verify():
    """验证所有修复正确执行"""
    print("\n" + "="*60)
    print("VERIFICATION")
    print("="*60)
    
    # 5a. 验证气候旧表已删除
    climate_db = os.path.join(BASE, 'cattle_climate.db')
    if os.path.exists(climate_db):
        conn = sqlite3.connect(climate_db)
        remaining = []
        for t in CLIMATE_STALE_TABLES:
            check = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,)
            ).fetchone()
            if check:
                remaining.append(t)
        conn.close()
        if remaining:
            print(f"WARNING: Climate stale tables still exist: {remaining}")
        else:
            print("OK: All 11 NOAA PSL stale tables deleted from cattle_climate.db")
    
    # 5b. 验证 dairy 重复表已删除
    usa_db = os.path.join(BASE, 'cattle_usa.db')
    if os.path.exists(usa_db):
        conn = sqlite3.connect(usa_db)
        remaining_usa = []
        remaining_usda = []
        for t in DAIRY_TABLES:
            check = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,)
            ).fetchone()
            if check:
                remaining_usa.append(t)
            usda_name = t.replace('usa_dairy_', 'usda_dairy_')
            check2 = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (usda_name,)
            ).fetchone()
            if check2:
                remaining_usda.append(usda_name)
        conn.close()
        if remaining_usa:
            print(f"WARNING: usa_dairy_* tables still exist: {remaining_usa}")
        else:
            print("OK: All usa_dairy_* duplicate tables deleted")
        print(f"OK: {len(remaining_usda)} usda_dairy_* tables retained")
    
    # 5c. 验证列名修复
    if os.path.exists(usa_db):
        conn = sqlite3.connect(usa_db)
        bad = []
        good = []
        for t in POLLUTED_TABLES:
            check = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,)
            ).fetchone()
            if check:
                cols = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
                col_names = [c[1] for c in cols]
                if col_names == CORRECT_COLS:
                    good.append(t)
                else:
                    bad.append((t, col_names))
        conn.close()
        if bad:
            print(f"WARNING: Column names still polluted: {bad}")
        else:
            print(f"OK: All {len(good)} tables have correct column names: {CORRECT_COLS}")
    
    # 5d. 验证重复DB已删除
    nz_dup = os.path.join(BASE, 'cattle_nz_1783372596.db')
    oecd = os.path.join(BASE, 'cattle_oecd.db')
    if os.path.exists(nz_dup):
        print("WARNING: cattle_nz_1783372596.db still exists")
    else:
        print("OK: cattle_nz_1783372596.db deleted")
    if os.path.exists(oecd):
        print("WARNING: cattle_oecd.db still exists")
    else:
        print("OK: cattle_oecd.db deleted")
    
    # 5e. 表计数
    print("\n--- Final Table Counts ---")
    for db_name in sorted(os.listdir(BASE)):
        if db_name.endswith('.db') and not db_name.startswith('_'):
            db_path = os.path.join(BASE, db_name)
            conn = sqlite3.connect(db_path)
            count = conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_%' AND name != 'fetch_state'"
            ).fetchone()[0]
            conn.close()
            print(f"  {db_name}: {count} tables")


if __name__ == '__main__':
    print("="*60)
    print("Cattle Global DB Fix Script")
    print(f"Backup: {BACKUP_DIR}")
    print("="*60)
    
    print("\n[1/4] Deleting stale NOAA PSL climate tables...")
    delete_stale_climate_tables()
    
    print("\n[2/4] Deleting duplicate usa_dairy_* tables...")
    delete_duplicate_dairy_tables()
    
    print("\n[3/4] Fixing polluted column names (21 tables)...")
    fix_polluted_columns()
    
    print("\n[4/4] Deleting duplicate/empty databases...")
    delete_duplicate_databases()
    
    verify()
    
    print("\nDone! Backup saved to:", BACKUP_DIR)
