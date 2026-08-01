"""精确孤儿表分析 - DB 表名反向搜索代码"""
import sqlite3, re
from pathlib import Path

# 1. Get all tables from all DBs
base = Path('C:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global')
dbs = list(base.glob('*.db'))
all_db_tables = {}
for db_path in dbs:
    conn = sqlite3.connect(str(db_path))
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '\\_%' ESCAPE '\\'"
    ).fetchall()
    all_db_tables[db_path.name] = {t[0] for t in tables}
    conn.close()

all_table_names = set()
for tables in all_db_tables.values():
    all_table_names.update(tables)
print(f"DB tables: {len(all_table_names)} across {len(dbs)} DBs")

# 2. Search all collector/adapter/handler/config files for each table name
code_dir = Path('C:/Users/Scarcity/Desktop/Data-analysis/backend/src/apps/crawler/cattle_global')
py_files = list(code_dir.rglob('*.py'))
print(f"Code files: {len(py_files)}")

matched = set()
for t in all_table_names:
    for py_file in py_files:
        try:
            content = py_file.read_text(encoding='utf-8', errors='ignore')
            if t in content:
                matched.add(t)
                break
        except:
            pass

orphans = all_table_names - matched
print(f"\nMatched: {len(matched)}, Orphans: {len(orphans)}")

if orphans:
    print("\n=== TRUE ORPHANS (in DB but NOT in any code) ===")
    for db_name, tables in sorted(all_db_tables.items()):
        for t in sorted(tables & orphans):
            conn = sqlite3.connect(str(base / db_name))
            cnt = conn.execute(f'SELECT COUNT(*) FROM [{t}]').fetchone()[0]
            conn.close()
            print(f"  {db_name} / {t} ({cnt} rows)")

# Also find tables referenced in code but NOT in any DB
print("\n=== MISSING TABLES (in code but NOT in any DB) ===")
code_tables_in_code = set()
for py_file in py_files:
    try:
        content = py_file.read_text(encoding='utf-8', errors='ignore')
        for t in all_table_names:
            if t in content:
                code_tables_in_code.add(t)
        # Also look for table names that might be generated dynamically
        for m in re.finditer(r"TABLE_NAME\s*=\s*'([^']+)'", content):
            code_tables_in_code.add(m.group(1))
        for m in re.finditer(r'table_name\s*=\s*"([^"]+)"', content):
            code_tables_in_code.add(m.group(1))
    except:
        pass

missing = code_tables_in_code - all_table_names
if missing:
    for t in sorted(missing):
        print(f"  {t}")
else:
    print("  None")
