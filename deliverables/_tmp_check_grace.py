import sqlite3, os, glob

# grace_tws 表状态
p = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_climate.db'
conn = sqlite3.connect(p)
print('=== grace_tws ===')
try:
    n = conn.execute('SELECT COUNT(*) FROM grace_tws').fetchone()[0]
    mx = conn.execute('SELECT MAX(date) FROM grace_tws').fetchone()[0]
    print(f'  rows={n} max_date={mx}')
    rows = conn.execute('SELECT region, MAX(date) FROM grace_tws GROUP BY region ORDER BY MAX(date) DESC').fetchall()
    for r in rows:
        print('  ', r)
except Exception as e:
    print('  ERR', e)
conn.close()

# 本地 CSV 文件
print('=== data/grace CSV ===')
for f in glob.glob(r'c:\Users\Scarcity\Desktop\Data-analysis\data\grace\*'):
    print(' ', f, os.path.getsize(f))
