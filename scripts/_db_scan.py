"""全量 DB 扫描：空表 + 数据新鲜度 + 冗余表"""
import sqlite3, csv
from pathlib import Path
from collections import defaultdict

base = Path('C:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global')
dbs = sorted(base.glob('*.db'))
dbs += sorted(Path('C:/Users/Scarcity/Desktop/Data-analysis/database/data').glob('cattle_*.db'))

date_patterns = ['date','time','year','week','month','refdate','period','market_year',
    'week_ending','report_date','end_date','begin_date','release_date','trade_date',
    'slaughter_date','report_date','month_year','record_date','value_date']

results = []
for db_path in dbs:
    db_name = db_path.name
    print(f"Scanning {db_name}...")
    try:
        conn = sqlite3.connect(str(db_path))
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        for (tname,) in tables:
            try:
                cnt = conn.execute(f'SELECT COUNT(*) FROM [{tname}]').fetchone()[0]
            except Exception:
                cnt = -1

            cols_info = conn.execute(f'PRAGMA table_info([{tname}])').fetchall()
            col_names = [c[1].lower() for c in cols_info]
            schema_cols = ', '.join(c[1] for c in cols_info[:8])

            latest_date_col = ''
            latest_date_val = ''
            for dp in date_patterns:
                for mc in col_names:
                    if dp in mc:
                        try:
                            val = conn.execute(
                                f'SELECT MAX([{mc}]) FROM [{tname}] WHERE [{mc}] IS NOT NULL AND [{mc}] != \'\''
                            ).fetchone()[0]
                            if val is not None:
                                sv = str(val)
                                if latest_date_val == '' or sv > latest_date_val:
                                    latest_date_val = sv
                                    latest_date_col = mc
                        except Exception:
                            pass

            is_empty = (cnt == 0)
            is_stale = False
            if latest_date_val:
                lv = latest_date_val.strip()
                if len(lv) >= 10:
                    is_stale = lv < '2025-01-01'
                elif len(lv) == 4 and lv.isdigit():
                    is_stale = int(lv) < 2025

            results.append({
                'db_name': db_name,
                'table_name': tname,
                'row_count': cnt,
                'latest_date_col': latest_date_col,
                'latest_date_val': latest_date_val,
                'is_empty': is_empty,
                'is_stale': is_stale,
                'schema_cols': schema_cols[:150],
            })
        conn.close()
    except Exception as e:
        results.append({
            'db_name': db_name, 'table_name': 'ERROR', 'row_count': -1,
            'latest_date_col': '', 'latest_date_val': str(e),
            'is_empty': False, 'is_stale': False, 'schema_cols': ''
        })

# Write CSV
out = Path('C:/Users/Scarcity/Desktop/Data-analysis/data/cattle_global/_db_scan_20260801.csv')
with open(out, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=['db_name','table_name','row_count','latest_date_col','latest_date_val','is_empty','is_stale','schema_cols'])
    w.writeheader()
    for r in results:
        w.writerow(r)

    # Summary
    summary = defaultdict(lambda: {'tables':0, 'rows':0, 'empty':0, 'stale':0})
    for r in results:
        s = summary[r['db_name']]
        s['tables'] += 1
        if r['row_count'] > 0:
            s['rows'] += r['row_count']
        if r['is_empty']:
            s['empty'] += 1
        if r['is_stale']:
            s['stale'] += 1

    w.writerow({})
    w.writerow({'db_name':'=== SUMMARY ===','table_name':'','row_count':'','latest_date_col':'','latest_date_val':'','is_empty':'','is_stale':'','schema_cols':''})
    total_tables = total_rows = total_empty = total_stale = 0
    for dbn, s in sorted(summary.items()):
        w.writerow({
            'db_name': dbn,
            'table_name': f'TOTAL: {s["tables"]} tables',
            'row_count': s['rows'],
            'latest_date_col': f'EMPTY: {s["empty"]}',
            'latest_date_val': f'STALE: {s["stale"]}',
            'is_empty': '', 'is_stale': '', 'schema_cols': ''
        })
        total_tables += s['tables']
        total_rows += s['rows']
        total_empty += s['empty']
        total_stale += s['stale']

    w.writerow({
        'db_name': 'GRAND TOTAL',
        'table_name': f'{total_tables} tables',
        'row_count': total_rows,
        'latest_date_col': f'EMPTY: {total_empty}',
        'latest_date_val': f'STALE: {total_stale}',
        'is_empty': '', 'is_stale': '', 'schema_cols': ''
    })

print(f'\nDone. {len(results)} tables across {len(dbs)} DBs.')
print(f'Empty: {total_empty}, Stale: {total_stale}, Total rows: {total_rows}')
print(f'CSV: {out}')
