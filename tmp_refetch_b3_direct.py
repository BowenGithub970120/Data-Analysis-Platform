"""curl_cffi 直连（不用代理），v8 chart API + crumb"""
import sqlite3, time, json
from datetime import datetime
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0'

TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

sem = cr.Session()
sem.impersonate = "chrome124"
sem.headers.update({'User-Agent': UA})

# Get crumb
print("Getting crumb...")
try:
    r0 = sem.get('https://fc.yahoo.com/')
    print(f'  fc.yahoo.com: {r0.status_code}')
except Exception as e:
    print(f'  fc.yahoo.com error: {e}')

try:
    r0b = sem.get('https://finance.yahoo.com/')
    print(f'  finance.yahoo.com: {r0b.status_code}')
except Exception as e:
    print(f'  finance error: {e}')

try:
    r1 = sem.get('https://query2.finance.yahoo.com/v1/test/getcrumb')
    crumb = r1.text.strip() if r1.status_code == 200 else None
    print(f'  Crumb: {r1.status_code}, {crumb}')
except Exception as e:
    print(f'  Crumb error: {e}')
    crumb = None

if not crumb:
    print("No crumb! Trying without...")
    crumb = ""

conn = sqlite3.connect(DB)
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(f'DB connected, tables: {tables}')

for symbol, name in TARGETS.items():
    print(f'\n=== {symbol} ({name}) ===')
    
    p1 = int(datetime(2020, 1, 1).timestamp())
    p2 = int(time.time())
    
    url = f'https://query2.finance.yahoo.com/v8/finance/chart/{symbol}'
    params = {
        'period1': p1,
        'period2': p2,
        'interval': '1d',
        'events': 'history',
        'includeAdjustedClose': 'true',
    }
    if crumb:
        params['crumb'] = crumb
    
    resp = sem.get(url, params=params)
    print(f'  HTTP {resp.status_code}')
    
    if resp.status_code == 429:
        print('  RATE LIMITED')
        continue
    if resp.status_code != 200:
        print(f'  Body: {resp.text[:200]}')
        continue
    
    data = resp.json()
    result = data.get('chart', {}).get('result', [])
    if not result:
        print('  No result')
        continue
    
    ts = result[0].get('timestamp', [])
    quote = result[0].get('indicators', {}).get('quote', [{}])[0]
    
    count = 0
    for i, t in enumerate(ts):
        date_str = datetime.utcfromtimestamp(t).strftime('%Y-%m-%d')
        c = quote.get('close', [])[i] if i < len(quote.get('close', [])) else None
        if c is None:
            continue
        
        o = quote.get('open', [])[i] if i < len(quote.get('open', [])) else None
        h = quote.get('high', [])[i] if i < len(quote.get('high', [])) else None
        l = quote.get('low', [])[i] if i < len(quote.get('low', [])) else None
        v = quote.get('volume', [])[i] if i < len(quote.get('volume', [])) else None
        
        conn.execute("""
            INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date, symbol) DO UPDATE SET
                symbol_name=excluded.symbol_name, open=excluded.open,
                high=excluded.high, low=excluded.low, close=excluded.close,
                volume=excluded.volume
        """, (date_str, symbol, name, o, h, l, c, v))
        count += 1
    
    conn.commit()
    print(f'  Written: {count} rows')
    time.sleep(2)

# Verify
print('\n=== Verify ===')
for sym in ["JBSS3.SA", "MRFG3.SA", "BEEF3.SA"]:
    r = conn.execute(
        "SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)
    ).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
    rows3 = conn.execute(
        "SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)
    ).fetchall()
    for r2 in rows3:
        print(f'  {r2}')

conn.close()
print('Done!')
