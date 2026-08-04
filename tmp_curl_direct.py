"""curl_cffi 直连 Yahoo v8 chart API - 不走 yfinance SDK"""
import sqlite3, time, json
from datetime import datetime
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

conn = sqlite3.connect(DB)

# Get crumb first - no proxy, raw curl_cffi
print("Getting crumb...")
crum = cr.Session()
crum.impersonate = "chrome124"
crum.headers.update({'User-Agent': UA})

try:
    r = crum.get('https://fc.yahoo.com/', timeout=10)
    print(f'  fc.yahoo.com: {r.status_code}')
except Exception as e:
    print(f'  fc error: {e}')

try:
    r2 = crum.get('https://query2.finance.yahoo.com/v1/test/getcrumb', timeout=10)
    crumb = r2.text.strip() if r2.status_code == 200 else ''
    print(f'  crumb: {r2.status_code} -> {crumb[:40]}')
except Exception as e:
    print(f'  crumb error: {e}')
    crumb = ''

# Now fetch chart data for each symbol
for symbol, name in TARGETS.items():
    print(f'\n=== {symbol} ({name}) ===')
    
    sem = cr.Session()
    sem.impersonate = "chrome124"
    sem.headers.update({'User-Agent': UA, 'Accept': '*/*'})
    
    p1 = int(datetime(2020, 1, 1).timestamp())
    p2 = int(time.time())
    
    url = f'https://query2.finance.yahoo.com/v8/finance/chart/{symbol}'
    params = {
        'period1': p1, 'period2': p2, 'interval': '1d',
        'events': 'history', 'includeAdjustedClose': 'true',
    }
    if crumb:
        params['crumb'] = crumb
    
    try:
        resp = sem.get(url, params=params, timeout=30)
    except Exception as e:
        print(f'  Request error: {e}')
        continue
    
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
        print('  No result in response')
        continue
    
    ts = result[0].get('timestamp', [])
    quote = result[0].get('indicators', {}).get('quote', [{}])[0]
    closes = quote.get('close', [])
    opens = quote.get('open', [])
    highs = quote.get('high', [])
    lows = quote.get('low', [])
    volumes = quote.get('volume', [])
    
    count = 0
    for i, t in enumerate(ts):
        date_str = datetime.utcfromtimestamp(t).strftime('%Y-%m-%d')
        def sv(arr, i):
            if i < len(arr) and arr[i] is not None:
                return float(arr[i])
            return None
        c = sv(closes, i)
        if c is None:
            continue
        
        conn.execute("""
            INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date, symbol) DO UPDATE SET
                symbol_name=excluded.symbol_name, open=excluded.open,
                high=excluded.high, low=excluded.low, close=excluded.close,
                volume=excluded.volume
        """, (date_str, symbol, name, sv(opens, i), sv(highs, i), sv(lows, i), c, sv(volumes, i)))
        count += 1
    
    conn.commit()
    print(f'  Written: {count} rows')
    time.sleep(3)

# Verify
print('\n=== Verify ===')
for sym in ["JBSS3.SA", "MRFG3.SA", "BEEF3.SA"]:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
    if r[0] > 0:
        rows = conn.execute("SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)).fetchall()
        for r2 in rows:
            print(f'  {r2}')

conn.close()
print('Done!')
