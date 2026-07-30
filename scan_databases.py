#!/usr/bin/env python3
"""
Comprehensive database scanner: finds all tables, row counts, and date ranges.
Outputs: empty tables, stale tables (>6 months), healthy tables.
"""
import sqlite3
import os
import glob
import json
from datetime import datetime, timedelta

# 6 months ago cutoff
CUTOFF_DATE = datetime.now() - timedelta(days=180)
CUTOFF_STR = CUTOFF_DATE.strftime('%Y-%m-%d')

# All .db files found
DB_FILES = [
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\customer_management.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\base_data.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\article_management.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\datacenter.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\crawler\wechat_miniapp.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\crawler\mooket_products.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\overseas_live_cattle.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\crawler\wechat_oa.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_fao.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_new_zealand.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_uk.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_uruguay.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\iam.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_canada.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mexico.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_paraguay.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_japan.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_korea.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_south_africa.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_australia.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\cattle_global.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_climate.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_europe.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\scheduler\scheduler.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\market_insight.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\backend\data\logs.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_global.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\global_psd.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_argentina.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\shipping_freight.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\backend\data\cattle_global_jobs.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\unified.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\profit_analysis.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\crawler\beef_cattle_articles.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\crawler\roujiaosuo_products.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\market_prices.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\cattle_fao.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\logs.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\database\data\cattle_argentina.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_india.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_comtrade.db",
    r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_usa.db",
]

# Date-related column name patterns (case-insensitive)
DATE_PATTERNS = [
    'date', 'report_date', 'year', 'inserted_at', 'created_at', 'updated_at',
    'reportdate', 'data_date', 'trade_date', 'period', 'month', 'time',
    'timestamp', 'dt', 'record_date', 'pub_date', 'publish_date', 'week',
    'slaughter_date', 'import_date', 'export_date', 'price_date', 'ship_date',
    'crawl_date', 'fetch_date', 'report_year', 'fiscal_year'
]

def is_date_column(col_name):
    """Check if column name suggests it contains date/time data."""
    col_lower = col_name.lower().replace('_', '')
    for pat in DATE_PATTERNS:
        if pat in col_lower:
            return True
    return False

def get_db_short_name(db_path):
    """Get a short display name for the database."""
    # Extract relative path parts for display
    parts = db_path.replace('\\', '/').split('/')
    # Find 'data' or 'backend' and show from there
    for i, p in enumerate(parts):
        if p in ('data', 'database', 'backend'):
            return '/'.join(parts[i:])
    return parts[-1]

def scan_database(db_path):
    """Scan a single SQLite database and return its stats."""
    result = {
        'path': db_path,
        'short_name': get_db_short_name(db_path),
        'size_bytes': 0,
        'size_mb': 0,
        'tables': [],
        'error': None
    }
    
    if not os.path.exists(db_path):
        result['error'] = 'File not found'
        return result
    
    result['size_bytes'] = os.path.getsize(db_path)
    result['size_mb'] = round(result['size_bytes'] / (1024 * 1024), 2)
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get all tables (excluding sqlite_* internal)
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [row[0] for row in cursor.fetchall()]
        
        for table_name in tables:
            table_info = {
                'name': table_name,
                'row_count': 0,
                'columns': [],
                'date_columns': [],
                'min_date': None,
                'max_date': None,
                'date_range': None,
                'days_behind': None,
                'status': 'unknown'  # empty / stale / healthy
            }
            
            # Get column info
            try:
                cursor.execute(f"PRAGMA table_info('{table_name}')")
                cols = cursor.fetchall()
                table_info['columns'] = [c['name'] for c in cols]
                table_info['col_count'] = len(cols)
                
                # Identify date columns
                date_cols = [c['name'] for c in cols if is_date_column(c['name'])]
                table_info['date_columns'] = date_cols
            except Exception as e:
                table_info['columns'] = []
                table_info['col_count'] = 0
                table_info['date_columns'] = []
            
            # Get row count
            try:
                cursor.execute(f'SELECT COUNT(*) FROM "{table_name}"')
                table_info['row_count'] = cursor.fetchone()[0]
            except Exception as e:
                table_info['row_count'] = -1  # error
                table_info['error'] = str(e)
            
            # For non-empty tables, try to find date ranges
            if table_info['row_count'] > 0 and table_info['date_columns']:
                for dcol in table_info['date_columns']:
                    try:
                        # Try to find min/max
                        cursor.execute(f'SELECT MIN("{dcol}"), MAX("{dcol}") FROM "{table_name}" WHERE "{dcol}" IS NOT NULL AND "{dcol}" != ""')
                        row = cursor.fetchone()
                        if row and row[0] is not None:
                            min_val = str(row[0])
                            max_val = str(row[1])
                            table_info['min_date'] = min_val
                            table_info['max_date'] = max_val
                            table_info['date_range'] = f"{min_val} ~ {max_val}"
                            
                            # Try to parse max date and calculate days behind
                            try:
                                # Try common date formats
                                for fmt in ['%Y-%m-%d', '%Y-%m-%d %H:%M:%S', '%Y/%m/%d', '%Y%m%d', '%Y', '%Y-%m']:
                                    try:
                                        parsed = datetime.strptime(max_val[:len(fmt)], fmt)
                                        days_behind = (datetime.now() - parsed).days
                                        table_info['days_behind'] = days_behind
                                        break
                                    except:
                                        continue
                            except:
                                pass
                            
                            break  # Found a working date column
                    except Exception as e:
                        continue
            
            # Determine status
            if table_info['row_count'] == 0:
                table_info['status'] = 'empty'
            elif table_info['row_count'] == -1:
                table_info['status'] = 'error'
            elif table_info['days_behind'] is not None and table_info['days_behind'] > 180:
                table_info['status'] = 'stale'
            elif table_info['row_count'] > 0:
                table_info['status'] = 'healthy'
            
            result['tables'].append(table_info)
        
        conn.close()
    except Exception as e:
        result['error'] = str(e)
    
    return result

def main():
    print("=" * 100)
    print("DATABASE SCANNING REPORT")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Stale cutoff: {CUTOFF_STR} (data older than 180 days considered stale)")
    print("=" * 100)
    
    all_results = []
    
    for db_path in DB_FILES:
        print(f"\nScanning: {db_path} ...", end=' ')
        result = scan_database(db_path)
        all_results.append(result)
        if result['error']:
            print(f"ERROR: {result['error']}")
        else:
            print(f"OK ({result['size_mb']} MB, {len(result['tables'])} tables)")
    
    print("\n\n" + "=" * 100)
    print("DATABASE OVERVIEW")
    print("=" * 100)
    print(f"| {'Database':<50} | {'Size':>8} | {'Tables':>6} | {'Total Rows':>12} |")
    print(f"|{'-'*52}|{'-'*10}|{'-'*8}|{'-'*14}|")
    
    for r in all_results:
        if r['error']:
            total_rows = 'ERROR'
        else:
            total_rows = sum(t['row_count'] for t in r['tables'] if t['row_count'] > 0)
        print(f"| {r['short_name']:<50} | {r['size_mb']:>7.2f}MB | {len(r['tables']):>6} | {str(total_rows):>12} |")
    
    # Collect empty tables
    print("\n\n" + "=" * 100)
    print("EMPTY TABLES (row_count = 0)")
    print("=" * 100)
    print(f"| {'Database':<50} | {'Table':<30} | {'Columns':>7} |")
    print(f"|{'-'*52}|{'-'*32}|{'-'*9}|")
    
    empty_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['status'] == 'empty':
                empty_count += 1
                print(f"| {r['short_name']:<50} | {t['name']:<30} | {t.get('col_count', 0):>7} |")
    
    if empty_count == 0:
        print("| (No empty tables found) |")
    print(f"\nTotal empty tables: {empty_count}")
    
    # Collect stale tables
    print("\n\n" + "=" * 100)
    print(f"STALE TABLES (latest data > 180 days old, cutoff: {CUTOFF_STR})")
    print("=" * 100)
    print(f"| {'Database':<50} | {'Table':<30} | {'Rows':>10} | {'Latest Date':<20} | {'Days Behind':>11} |")
    print(f"|{'-'*52}|{'-'*32}|{'-'*12}|{'-'*22}|{'-'*13}|")
    
    stale_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['status'] == 'stale':
                stale_count += 1
                max_d = t.get('max_date', 'N/A') or 'N/A'
                days = t.get('days_behind', 'N/A')
                days_str = str(days) if days is not None else 'N/A'
                print(f"| {r['short_name']:<50} | {t['name']:<30} | {t['row_count']:>10,} | {max_d:<20} | {days_str:>11} |")
    
    if stale_count == 0:
        print("| (No stale tables found) |")
    print(f"\nTotal stale tables: {stale_count}")
    
    # Collect healthy tables
    print("\n\n" + "=" * 100)
    print("HEALTHY TABLES (data within 180 days)")
    print("=" * 100)
    print(f"| {'Database':<50} | {'Table':<30} | {'Rows':>10} | {'Latest Date':<20} |")
    print(f"|{'-'*52}|{'-'*32}|{'-'*12}|{'-'*22}|")
    
    healthy_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['status'] == 'healthy':
                healthy_count += 1
                max_d = t.get('max_date', 'N/A') or 'N/A'
                print(f"| {r['short_name']:<50} | {t['name']:<30} | {t['row_count']:>10,} | {max_d:<20} |")
    
    print(f"\nTotal healthy tables: {healthy_count}")
    
    # Tables without date columns (can't determine staleness)
    print("\n\n" + "=" * 100)
    print("TABLES WITH DATA BUT NO DATE COLUMNS (can't determine staleness)")
    print("=" * 100)
    print(f"| {'Database':<50} | {'Table':<30} | {'Rows':>10} | {'Columns':<50} |")
    print(f"|{'-'*52}|{'-'*32}|{'-'*12}|{'-'*52}|")
    
    nodate_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['status'] == 'healthy' and not t.get('date_columns'):
                nodate_count += 1
                cols = ', '.join(t.get('columns', [])[:8])
                if len(t.get('columns', [])) > 8:
                    cols += '...'
                print(f"| {r['short_name']:<50} | {t['name']:<30} | {t['row_count']:>10,} | {cols:<50} |")
    
    print(f"\nTotal tables without date columns: {nodate_count}")
    
    # Summary
    print("\n\n" + "=" * 100)
    print("SUMMARY")
    print("=" * 100)
    total_dbs = len(all_results)
    total_tables = sum(len(r['tables']) for r in all_results)
    total_rows_all = sum(sum(t['row_count'] for t in r['tables'] if t['row_count'] > 0) for r in all_results)
    error_dbs = [r for r in all_results if r['error']]
    
    print(f"Total databases scanned: {total_dbs}")
    print(f"Databases with errors: {len(error_dbs)}")
    if error_dbs:
        for e in error_dbs:
            print(f"  - {e['short_name']}: {e['error']}")
    print(f"Total tables: {total_tables}")
    print(f"Total rows (all DBs): {total_rows_all:,}")
    print(f"Empty tables: {empty_count}")
    print(f"Stale tables: {stale_count}")
    print(f"Healthy tables: {healthy_count}")
    print(f"Tables without date columns: {nodate_count}")

if __name__ == '__main__':
    main()
