#!/usr/bin/env python3
"""Audit verification script - checks DB tables vs frontend references"""
import sqlite3, os, re, json

DB_DIR = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global'
SRC_DIR = r'C:\Users\Scarcity\Desktop\Data-analysis\src\utils\cattle-global'

# 1. Collect all table names + row counts from DBs
all_db_tables = {}
for f in os.listdir(DB_DIR):
    if f.endswith('.db') and not f.startswith('_tmp'):
        db_name = f.replace('.db', '')
        db_path = os.path.join(DB_DIR, f)
        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
            tables = [r[0] for r in cur.fetchall()]
            for t in tables:
                try:
                    cur.execute(f'SELECT COUNT(*) FROM "{t}"')
                    cnt = cur.fetchone()[0]
                except:
                    cnt = -1
                all_db_tables[f'{db_name}.{t}'] = cnt
            conn.close()
        except Exception as e:
            print(f'ERROR {db_name}: {e}')

# 2. Collect all tbl() references from frontend
tbl_pattern = re.compile(r"tbl\(\s*\w+\s*,\s*['\"]([^'\"]+)['\"]")
data_pattern = re.compile(r"(?:data|allTables)\[['\"]([^'\"]+)['\"]\]")

frontend_refs = set()
for root, dirs, files in os.walk(SRC_DIR):
    if '__tests__' in root:
        continue
    for fname in files:
        if not fname.endswith('.ts'):
            continue
        fpath = os.path.join(root, fname)
        with open(fpath, 'r', encoding='utf-8') as f:
            content = f.read()
        for m in tbl_pattern.finditer(content):
            frontend_refs.add(m.group(1))
        for m in data_pattern.finditer(content):
            frontend_refs.add(m.group(1))

# 3. Cross-reference
# Build lookup: for each frontend ref, find matching DB table
def find_in_db(ref_name):
    """Check if a frontend table ref exists in any DB"""
    # Direct match: table name in some DB
    for db_key in all_db_tables:
        db_tbl = db_key.split('.', 1)[1]
        if db_tbl == ref_name:
            return db_key, all_db_tables[db_key]
    # Cross-db ref: cattle_xxx__yyy → table yyy in cattle_xxx.db
    if '__' in ref_name:
        parts = ref_name.split('__', 1)
        db_part = parts[0]
        tbl_part = parts[1]
        key = f'{db_part}.{tbl_part}'
        if key in all_db_tables:
            return key, all_db_tables[key]
    return None, None

print('=' * 70)
print('CATTLE GLOBAL AUDIT VERIFICATION')
print('=' * 70)
print(f'Frontend unique table refs: {len(frontend_refs)}')
print(f'Backend DB tables: {len(all_db_tables)}')
print()

# Categorize
ok_tables = []
empty_tables = []
missing_tables = []
cross_db_tables = []

for ref in sorted(frontend_refs):
    db_key, cnt = find_in_db(ref)
    if db_key is None:
        missing_tables.append(ref)
    elif cnt == 0:
        empty_tables.append((ref, db_key))
    else:
        ok_tables.append((ref, db_key, cnt))

# Check for cross-db refs separately
cross_db_refs = [r for r in frontend_refs if '__' in r]

print(f'OK (has data): {len(ok_tables)}')
print(f'Empty (0 rows): {len(empty_tables)}')
print(f'Missing (not in DB): {len(missing_tables)}')
print(f'Cross-db refs: {len(cross_db_refs)}')
print()

print('=== OK TABLES (has data) ===')
for ref, db_key, cnt in ok_tables:
    if '__' not in ref:
        print(f'  {ref} -> {db_key}: {cnt} rows')

print()
print('=== EMPTY TABLES (0 rows) ===')
for ref, db_key in empty_tables:
    print(f'  {ref} -> {db_key}: 0 rows')

print()
print('=== MISSING TABLES ===')
for ref in missing_tables:
    print(f'  {ref}')

print()
print('=== CROSS-DB REFS ===')
for ref in cross_db_refs:
    db_key, cnt = find_in_db(ref)
    status = f'{cnt} rows' if cnt is not None else 'NOT FOUND'
    print(f'  {ref} -> {db_key}: {status}')

# v1/v2 residual check
print()
print('=== V1/V2 RESIDUAL CHECK ===')
v1_patterns = ['euro_cattle_herds', 'aus_slaughter', 'aus_meat_prod', 'magyp_mercosur_price_v2', 'magyp_international_price_v2']
for pat in v1_patterns:
    matches = [k for k in all_db_tables if pat in k]
    for m in matches:
        print(f'  DB table: {m} -> {all_db_tables[m]} rows')
    # Also check frontend
    if pat in frontend_refs:
        print(f'  Frontend ref: {pat} -> FOUND (should be _v2)')

# Check specific audit claims
print()
print('=== AUDIT CLAIM VERIFICATION ===')
claims = [
    ('euro_price_idx is empty (待采集)', 'cattle_europe', 'euro_price_idx', 0),
    ('comext_beef_trade is empty (待采集)', 'cattle_europe', 'comext_beef_trade', 0),
    ('euro_cattle_herds_v2 has data', 'cattle_europe', 'euro_cattle_herds_v2', None),
    ('aus_slaughter_v2 has data', 'cattle_australia', 'aus_slaughter_v2', None),
    ('aus_meat_prod_v2 has data', 'cattle_australia', 'aus_meat_prod_v2', None),
    ('magyp_mercosur_price exists (v1)', 'cattle_argentina', 'magyp_mercosur_price', None),
    ('magyp_international_price exists (v1)', 'cattle_argentina', 'magyp_international_price', None),
    ('magyp_mercosur_price_v2 NOT exists', 'cattle_argentina', 'magyp_mercosur_price_v2', 'MISS'),
    ('magyp_international_price_v2 NOT exists', 'cattle_argentina', 'magyp_international_price_v2', 'MISS'),
    ('inac_weekly_slaughter_ovinos has data', 'cattle_uruguay', 'inac_weekly_slaughter_ovinos', None),
]
for desc, db, tbl, expected in claims:
    key = f'{db}.{tbl}'
    actual = all_db_tables.get(key, 'NOT_FOUND')
    if expected == 'MISS':
        result = 'PASS' if actual == 'NOT_FOUND' else f'FAIL: found {actual} rows'
    elif expected == 0:
        result = 'PASS' if actual == 0 else f'FAIL: has {actual} rows'
    elif expected is None:
        result = f'OK: {actual} rows' if actual != 'NOT_FOUND' else 'FAIL: NOT FOUND'
    else:
        result = f'OK: {actual} rows'
    print(f'  [{result}] {desc}: {key} = {actual}')
