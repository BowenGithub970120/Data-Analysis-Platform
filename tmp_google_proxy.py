"""Google Finance 走代理 127.0.0.1:17891"""
import sqlite3, time, csv, io
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'
PROXY = 'http://127.0.0.1:17891'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0'

sem = cr.Session()
sem.proxies = {'http': PROXY, 'https': PROXY}
sem.impersonate = "chrome124"
sem.headers.update({'User-Agent': UA, 'Accept': 'text/csv,text/html,*/*'})

TARGETS = [
    ("BVMF:JBSS3", "JBSS3.SA", "JBS S.A."),
    ("BVMF:MRFG3", "MRFG3.SA", "Marfrig Global Foods"),
]

print("=== Google Finance via Proxy ===")
for gf_ticker, b3_sym, name in TARGETS:
    print(f'\n{gf_ticker} ({name})...')
    url = f'https://www.google.com/finance/historical?q={gf_ticker}&output=csv'
    try:
        r = sem.get(url, timeout=30)
        print(f'  HTTP {r.status_code}, len={len(r.text)}')
        if r.status_code == 200 and len(r.text) > 100:
            text = r.text.lstrip('\ufeff')
            reader = csv.reader(io.StringIO(text))
            next(reader, None)  # skip header
            conn = sqlite3.connect(DB)
            count = 0
            for row in reader:
                if len(row) < 5:
                    continue
                date_str = row[0]
                def tof(s):
                    try: return float(s.replace(',','')) if s and s.strip() and s.strip() != '-' else None
                    except: return None
                o, h, l, c = tof(row[1]), tof(row[2]), tof(row[3]), tof(row[4])
                v = tof(row[5]) if len(row) > 5 else None
                if c is None:
                    continue
                conn.execute("""
                    INSERT INTO b3_beef_stocks (date,symbol,symbol_name,open,high,low,close,volume)
                    VALUES(?,?,?,?,?,?,?,?)
                    ON CONFLICT(date,symbol) DO UPDATE SET
                        symbol_name=excluded.symbol_name,open=excluded.open,
                        high=excluded.high,low=excluded.low,close=excluded.close,
                        volume=excluded.volume
                """, (date_str, b3_sym, name, o, h, l, c, v))
                count += 1
            conn.commit()
            conn.close()
            print(f'  Written: {count}')
        else:
            print(f'  Header: {r.text[:100]}')
    except Exception as e:
        print(f'  Error: {str(e)[:100]}')
    time.sleep(2)

# Verify
conn = sqlite3.connect(DB)
print('\n=== Verify ===')
for sym in ["JBSS3.SA", "MRFG3.SA", "BEEF3.SA"]:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
    if r[0] > 0:
        rows = conn.execute("SELECT date,close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)).fetchall()
        for r2 in rows:
            print(f'  {r2}')
conn.close()
print('Done!')
