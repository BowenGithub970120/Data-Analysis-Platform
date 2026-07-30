#!/usr/bin/env python3
"""
Comprehensive database scanner v2: finds all tables, row counts, and date ranges.
Outputs: empty tables, stale tables (>6 months), healthy tables.
Handles encoding issues and saves to file.
"""
import sqlite3
import os
import sys
from datetime import datetime, timedelta

# Force UTF-8 output
sys.stdout.reconfigure(encoding='utf-8')

CUTOFF_DATE = datetime.now() - timedelta(days=180)
CUTOFF_STR = CUTOFF_DATE.strftime('%Y-%m-%d')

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

DATE_PATTERNS = [
    'date', 'report_date', 'year', 'inserted_at', 'created_at', 'updated_at',
    'reportdate', 'data_date', 'trade_date', 'period', 'month', 'time',
    'timestamp', 'dt', 'record_date', 'pub_date', 'publish_date', 'week',
    'slaughter_date', 'import_date', 'export_date', 'price_date', 'ship_date',
    'crawl_date', 'fetch_date', 'report_year', 'fiscal_year'
]

def is_date_column(col_name):
    col_lower = col_name.lower().replace('_', '')
    for pat in DATE_PATTERNS:
        if pat in col_lower:
            return True
    return False

def get_db_short_name(db_path):
    parts = db_path.replace('\\', '/').split('/')
    for i, p in enumerate(parts):
        if p in ('data', 'database', 'backend'):
            return '/'.join(parts[i:])
    return parts[-1]

def try_parse_date(val):
    """Try to parse a value as a date. Returns (datetime, original_string) or (None, original_string)."""
    if val is None:
        return None, None
    s = str(val).strip()
    if not s:
        return None, None
    
    # Try common date formats
    formats = [
        ('%Y-%m-%d %H:%M:%S', len('YYYY-MM-DD HH:MM:SS')),
        ('%Y-%m-%d', len('YYYY-MM-DD')),
        ('%Y/%m/%d', len('YYYY/MM/DD')),
        ('%Y%m%d', 8),
        ('%Y-%m', 7),
        ('%Y', 4),
        ('%d/%m/%Y', 10),
        ('%m/%d/%Y', 10),
        ('%Y-%m-%dT%H:%M:%S', len('YYYY-MM-DDTHH:MM:SS')),
    ]
    
    for fmt, flen in formats:
        try:
            chunk = s[:flen] if flen <= len(s) else s
            parsed = datetime.strptime(chunk, fmt)
            return parsed, s
        except:
            continue
    
    return None, s

def scan_database(db_path):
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
                'min_date_parsed': None,
                'max_date_parsed': None,
                'date_range': None,
                'days_behind': None,
                'status': 'unknown'
            }
            
            try:
                cursor.execute(f"PRAGMA table_info('{table_name}')")
                cols = cursor.fetchall()
                table_info['columns'] = [c['name'] for c in cols]
                table_info['col_count'] = len(cols)
                date_cols = [c['name'] for c in cols if is_date_column(c['name'])]
                table_info['date_columns'] = date_cols
            except:
                table_info['columns'] = []
                table_info['col_count'] = 0
                table_info['date_columns'] = []
            
            try:
                cursor.execute(f'SELECT COUNT(*) FROM "{table_name}"')
                table_info['row_count'] = cursor.fetchone()[0]
            except:
                table_info['row_count'] = -1
            
            # For non-empty tables, try to find date ranges
            if table_info['row_count'] > 0 and table_info['date_columns']:
                for dcol in table_info['date_columns']:
                    try:
                        cursor.execute(f'SELECT MIN("{dcol}"), MAX("{dcol}") FROM "{table_name}" WHERE "{dcol}" IS NOT NULL AND "{dcol}" != ""')
                        row = cursor.fetchone()
                        if row and row[0] is not None:
                            min_val = str(row[0])
                            max_val = str(row[1])
                            table_info['min_date'] = min_val
                            table_info['max_date'] = max_val
                            table_info['date_range'] = f"{min_val} ~ {max_val}"
                            
                            min_parsed, _ = try_parse_date(row[0])
                            max_parsed, _ = try_parse_date(row[1])
                            table_info['min_date_parsed'] = min_parsed
                            table_info['max_date_parsed'] = max_parsed
                            
                            if max_parsed:
                                table_info['days_behind'] = (datetime.now() - max_parsed).days
                            
                            break
                    except:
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

def sanitize(s):
    """Replace problematic characters for console output."""
    if s is None:
        return 'N/A'
    return str(s).encode('utf-8', errors='replace').decode('utf-8', errors='replace')

def main():
    output_lines = []
    
    header = f"""====================================================================================================
DATABASE SCANNING REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Stale cutoff: {CUTOFF_STR} (data older than 180 days considered stale)
===================================================================================================="""
    output_lines.append(header)
    print(header)
    
    all_results = []
    
    for db_path in DB_FILES:
        sys.stderr.write(f"Scanning: {get_db_short_name(db_path)} ... ")
        result = scan_database(db_path)
        all_results.append(result)
        if result['error']:
            sys.stderr.write(f"ERROR: {result['error']}\n")
        else:
            sys.stderr.write(f"OK ({result['size_mb']}MB, {len(result['tables'])} tables)\n")
    
    # === DATABASE OVERVIEW ===
    overview = f"""
====================================================================================================
DATABASE OVERVIEW
====================================================================================================
| {'Database':<50} | {'Size':>8} | {'Tables':>6} | {'Total Rows':>12} |
|{'-'*52}|{'-'*10}|{'-'*8}|{'-'*14}|"""
    output_lines.append(overview)
    print(overview)
    
    for r in all_results:
        if r['error']:
            total_rows = 'ERROR'
        else:
            total_rows = sum(t['row_count'] for t in r['tables'] if t['row_count'] > 0)
        line = f"| {sanitize(r['short_name']):<50} | {r['size_mb']:>7.2f}MB | {len(r['tables']):>6} | {str(total_rows):>12} |"
        output_lines.append(line)
        print(line)
    
    # === EMPTY TABLES ===
    empty_header = f"""
====================================================================================================
EMPTY TABLES (row_count = 0)
====================================================================================================
| {'Database':<50} | {'Table':<35} | {'Columns':>7} |"""
    output_lines.append(empty_header)
    print(empty_header)
    
    sep = f"|{'-'*52}|{'-'*37}|{'-'*9}|"
    output_lines.append(sep)
    print(sep)
    
    empty_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['status'] == 'empty':
                empty_count += 1
                line = f"| {sanitize(r['short_name']):<50} | {sanitize(t['name']):<35} | {t.get('col_count', 0):>7} |"
                output_lines.append(line)
                print(line)
    
    if empty_count == 0:
        line = "| (No empty tables found)                                                                                 |"
        output_lines.append(line)
        print(line)
    summary = f"\nTotal empty tables: {empty_count}"
    output_lines.append(summary)
    print(summary)
    
    # === STALE TABLES ===
    stale_header = f"""
====================================================================================================
STALE TABLES (latest data > 180 days old, cutoff: {CUTOFF_STR})
====================================================================================================
| {'Database':<50} | {'Table':<30} | {'Rows':>10} | {'Latest Date':<22} | {'Days Behind':>11} |"""
    output_lines.append(stale_header)
    print(stale_header)
    
    sep = f"|{'-'*52}|{'-'*32}|{'-'*12}|{'-'*24}|{'-'*13}|"
    output_lines.append(sep)
    print(sep)
    
    stale_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['status'] == 'stale':
                stale_count += 1
                max_d = sanitize(t.get('max_date', 'N/A') or 'N/A')
                days = t.get('days_behind', 'N/A')
                days_str = str(days) if days is not None else 'N/A'
                line = f"| {sanitize(r['short_name']):<50} | {sanitize(t['name']):<30} | {t['row_count']:>10,} | {max_d:<22} | {days_str:>11} |"
                output_lines.append(line)
                print(line)
    
    if stale_count == 0:
        line = "| (No stale tables found - note: tables without parseable dates may be misclassified)                   |"
        output_lines.append(line)
        print(line)
    summary = f"\nTotal stale tables (by parseable date): {stale_count}"
    output_lines.append(summary)
    print(summary)
    
    # === HEALTHY TABLES ===
    healthy_header = f"""
====================================================================================================
HEALTHY TABLES (data within 180 days, with parseable dates)
====================================================================================================
| {'Database':<50} | {'Table':<30} | {'Rows':>10} | {'Latest Date':<22} |"""
    output_lines.append(healthy_header)
    print(healthy_header)
    
    sep = f"|{'-'*52}|{'-'*32}|{'-'*12}|{'-'*24}|"
    output_lines.append(sep)
    print(sep)
    
    healthy_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['status'] == 'healthy' and t.get('max_date_parsed'):
                healthy_count += 1
                max_d = sanitize(t.get('max_date', 'N/A') or 'N/A')
                line = f"| {sanitize(r['short_name']):<50} | {sanitize(t['name']):<30} | {t['row_count']:>10,} | {max_d:<22} |"
                output_lines.append(line)
                print(line)
    
    summary = f"\nTotal healthy tables (with parseable dates): {healthy_count}"
    output_lines.append(summary)
    print(summary)
    
    # === TABLES WITH NO PARSEABLE DATES ===
    nodate_header = f"""
====================================================================================================
TABLES WITH DATA BUT NO PARSEABLE DATE (can't determine staleness)
====================================================================================================
| {'Database':<50} | {'Table':<30} | {'Rows':>10} | {'Date Columns Found':<30} | {'Sample Max':<20} |"""
    output_lines.append(nodate_header)
    print(nodate_header)
    
    sep = f"|{'-'*52}|{'-'*32}|{'-'*12}|{'-'*32}|{'-'*22}|"
    output_lines.append(sep)
    print(sep)
    
    nodate_count = 0
    for r in all_results:
        for t in r['tables']:
            if t['row_count'] > 0 and t['status'] == 'healthy' and not t.get('max_date_parsed'):
                nodate_count += 1
                dc = ', '.join(t.get('date_columns', ['NONE']))
                max_v = sanitize(str(t.get('max_date', 'N/A'))[:20])
                line = f"| {sanitize(r['short_name']):<50} | {sanitize(t['name']):<30} | {t['row_count']:>10,} | {sanitize(dc):<30} | {max_v:<20} |"
                output_lines.append(line)
                print(line)
    
    summary = f"\nTotal tables with data but no parseable date: {nodate_count}"
    output_lines.append(summary)
    print(summary)
    
    # === DETAILED: CORE DATABASES ===
    core_dbs = ['cattle_usa.db', 'cattle_global.db', 'cattle_australia.db', 'cattle_mla.db', 
                'cattle_brazil.db', 'cattle_argentina.db', 'cattle_europe.db', 'cattle_fao.db',
                'market_prices.db', 'market_insight.db']
    
    detailed_header = f"""
====================================================================================================
DETAILED: CORE CATTLE DATABASES (all tables with row counts & date ranges)
===================================================================================================="""
    output_lines.append(detailed_header)
    print(detailed_header)
    
    for r in all_results:
        short = r['short_name']
        is_core = any(core in short for core in core_dbs)
        if is_core and not r['error'] and r['tables']:
            db_header = f"\n--- {sanitize(short)} ({r['size_mb']}MB) ---"
            output_lines.append(db_header)
            print(db_header)
            
            for t in r['tables']:
                date_info = t.get('date_range', '') or ''
                if t.get('days_behind') is not None:
                    date_info += f" [{t['days_behind']}d behind]"
                status_mark = ''
                if t['status'] == 'empty':
                    status_mark = ' [EMPTY]'
                elif t['status'] == 'stale':
                    status_mark = ' [STALE]'
                
                line = f"  {sanitize(t['name']):<35} rows={t['row_count']:>10,}  date_cols={t['date_columns']}  range={sanitize(date_info)}{status_mark}"
                output_lines.append(line)
                print(line)
    
    # === SUMMARY ===
    total_dbs = len(all_results)
    total_tables = sum(len(r['tables']) for r in all_results)
    total_rows_all = sum(sum(t['row_count'] for t in r['tables'] if t['row_count'] > 0) for r in all_results)
    error_dbs = [r for r in all_results if r['error']]
    
    summary_block = f"""
====================================================================================================
FINAL SUMMARY
====================================================================================================
Total databases scanned: {total_dbs}
Databases with errors: {len(error_dbs)}"""
    output_lines.append(summary_block)
    print(summary_block)
    
    if error_dbs:
        for e in error_dbs:
            line = f"  - {sanitize(e['short_name'])}: {sanitize(e['error'])}"
            output_lines.append(line)
            print(line)
    
    summary2 = f"""
Total tables across all DBs: {total_tables}
Total rows across all DBs: {total_rows_all:,}
Empty tables (row=0): {empty_count}
Stale tables (>180d behind): {stale_count}
Healthy tables (with parseable dates): {healthy_count}
Tables with data but unparseable dates: {nodate_count}
"""
    output_lines.append(summary2)
    print(summary2)
    
    # Save to file
    report_path = r"c:\Users\Scarcity\Desktop\Data-analysis\database_scan_report.txt"
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(output_lines))
    
    print(f"\nReport saved to: {report_path}")

if __name__ == '__main__':
    main()
