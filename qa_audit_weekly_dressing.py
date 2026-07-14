"""QA: simulate extractWeeklyDressingGrafico extractor with realistic URU DB input.

The test loads 66 rows from inac_weekly_dressing_grafico, runs the same logic
the JS extractor uses, and asserts the output is NOT empty.

Bug: the JS source reads r.value_2 as the date column, but the date is in
r.value_1. value_2 actually holds the yield_4th value (e.g. '0.5477...').
"""
import re
import sqlite3

con = sqlite3.connect('data/cattle_global/cattle_uruguay.db')
cur = con.cursor()
cur.execute('SELECT * FROM inac_weekly_dressing_grafico')
cols = [d[0] for d in cur.description]
rows = [dict(zip(cols, row, strict=False)) for row in cur.fetchall()]
con.close()

def num(v):
    if v is None: return 0
    if isinstance(v, (int, float)):
        return float(v) if v == v else 0
    s = str(v).strip()
    if not s: return 0
    try: return float(s.replace(',', ''))
    except (ValueError, TypeError): return 0

# === Mirror the buggy JS code (lines 2240-2252) ===
out_buggy = []
for r in rows:
    fin = str(r.get('value_2') or '')[:10]   # BUG: should be value_1
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', fin): continue
    out_buggy.append({
        'date': fin,
        'yield4th': num(r.get('value_3')),
        'yield3rd': num(r.get('value_4'))
    })

# === Mirror the FIXED JS code (uses value_1) ===
out_fixed = []
for r in rows:
    fin = str(r.get('value_1') or '')[:10]
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', fin): continue
    out_fixed.append({
        'date': fin,
        'yield4th': num(r.get('value_2')),
        'yield3rd': num(r.get('value_3'))
    })

print(f'Source rows: {len(rows)}')
print(f'BUGGY  (current source uses value_2 for date):  {len(out_buggy)} rows')
print(f'FIXED  (use value_1 for date, value_2 for yield4th):  {len(out_fixed)} rows')

if out_fixed:
    print(f'FIXED date range: {out_fixed[0]["date"]} -> {out_fixed[-1]["date"]}')

# Assertions
assert len(out_buggy) == 0, f'Expected BUGGY to output 0 rows (showing the bug), got {len(out_buggy)}'
assert len(out_fixed) > 50, f'Expected FIXED to output > 50 rows, got {len(out_fixed)}'

print()
print('='*70)
print('QA TEST RESULT: BUG CONFIRMED in extractWeeklyDressingGrafico')
print('='*70)
print('The current source code reads r.value_2 as the date column, but in the')
print('table inac_weekly_dressing_grafico:')
print('  - value_1 contains the date string (e.g. "2013-09-28 00:00:00")')
print('  - value_2 contains the yield_4th value (e.g. "0.54778780...")')
print('  - value_3 contains the yield_3rd value (e.g. "0.60722860...")')
print()
print('As a result, the U10 "周度出肉率（4 段 / 3 段）" chart on the URU')
print('midstream tab will display 0 data points and show EmptyState.')
print()
print('Suggested fix in src/utils/cattle-global/country-aggregator.ts:2243:')
print('  const fin = String(r.value_1 || "").slice(0, 10)  // was value_2')
print('  out.push({')
print('    date: fin,')
print('    yield4th: num(r.value_2),  // was value_3')
print('    yield3rd: num(r.value_3)   // was value_4')
print('  })')
