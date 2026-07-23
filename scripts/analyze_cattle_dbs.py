#!/usr/bin/env python3
"""
分析所有 cattle_global/*.db 中非空表的脚本。
输出每个 DB 的所有表和行数。
"""

import sqlite3
import os
import sys
import json

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'cattle_global')

# 需要跳过的系统/元数据表
SKIP_TABLES = {'fetch_state', 'import_log', 'sqlite_sequence', '_meta_tables', '_meta_sources'}

def analyze_db(db_path):
    """分析单个数据库，返回表信息列表"""
    db_name = os.path.basename(db_path)
    results = []
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 获取所有表名
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [row[0] for row in cursor.fetchall()]
        
        for table in tables:
            # 跳过系统表
            if table in SKIP_TABLES or table.startswith('_meta') or table.startswith('sqlite_'):
                continue
            
            try:
                cursor.execute(f'SELECT COUNT(*) FROM [{table}]')
                count = cursor.fetchone()[0]
                results.append({
                    'table': table,
                    'rows': count,
                    'is_empty': count == 0
                })
            except Exception as e:
                results.append({
                    'table': table,
                    'rows': -1,
                    'is_empty': True,
                    'error': str(e)
                })
        
        conn.close()
    except Exception as e:
        print(f"ERROR opening {db_path}: {e}", file=sys.stderr)
    
    # 按行数降序排序
    results.sort(key=lambda x: x['rows'], reverse=True)
    return db_name, results

def main():
    all_results = {}
    total_non_empty = 0
    total_tables = 0
    total_empty = 0
    
    db_files = sorted([f for f in os.listdir(DATA_DIR) if f.endswith('.db')])
    
    print("=" * 100)
    print(f"{'DATABASE':<35} {'TABLE':<40} {'ROWS':>10} {'STATUS'}")
    print("=" * 100)
    
    for db_file in db_files:
        db_path = os.path.join(DATA_DIR, db_file)
        db_name, tables = analyze_db(db_path)
        all_results[db_name] = tables
        
        for t in tables:
            total_tables += 1
            status = "EMPTY" if t['is_empty'] else "OK"
            if t['rows'] > 0:
                total_non_empty += 1
            if t['rows'] == 0:
                total_empty += 1
            
            print(f"{db_name:<35} {t['table']:<40} {t['rows']:>10,} {status}")
    
    print("=" * 100)
    print(f"\nSUMMARY: Total tables={total_tables}, Non-empty={total_non_empty}, Empty/System={total_empty}")
    print()
    
    # 输出非空表摘要
    print("=" * 100)
    print("NON-EMPTY TABLES BY DATABASE:")
    print("=" * 100)
    for db_name, tables in all_results.items():
        non_empty = [t for t in tables if t['rows'] > 0]
        if non_empty:
            print(f"\n{db_name} ({len(non_empty)} non-empty tables):")
            for t in non_empty:
                print(f"  {t['table']:<40} {t['rows']:>12,} rows")
    
    # 输出 JSON 以便进一步处理
    with open(os.path.join(DATA_DIR, '..', 'db_analysis.json'), 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\nJSON output written to data/db_analysis.json")

if __name__ == '__main__':
    main()
