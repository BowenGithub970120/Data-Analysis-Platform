"""代理 curl_cffi + 获取 cookie/crumb 后直连 v8 chart API"""
import sqlite3, time, json
from datetime import datetime
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'
PROXY = 'http://127.0.0.1:17891'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

# Step 1: Proxy session to get cookies
print("Getting cookies via proxy...")
with cr.Session() as sem:
    sem.proxies = {'http': PROXY, 'https': PROXY}
    sem.impersonate = "chrome131"
    sem.headers.update({'User-Agent': UA})
    
    r = sem.get('https://finance.yahoo.com/', timeout=15)
    print(f'  finance.yahoo.com: {r.status_code}')
    
    # Extract cookies
    cookies = {}
    for cookie in sem.cookies.jar:
        cookies[cookie.name] = cookie.value
    print(f'  Cookies: {list(cookies.keys())}')
    
    # Get crumb
    r2 = sem.get('https://query2.finance.yahoo.com/v1/test/getcrumb', timeout=15)
    crumb = r2.text.strip() if r2.status_code == 200 else ''
    print(f'  Crumb: {r2.status_code} -> {crumb[:30]}')
    
    # Also try to request the chart endpoint via proxy directly
    # Maybe proxy works for some endpoints
    for symbol, name in TARGETS.items():
        print(f'\n=== {symbol} via proxy ({name}) ===')
        
        p1 = int(datetime(2020, 1, 1).timestamp())
        p2 = int(time.time())
        
        url = f'https://query2.finance.yahoo.com/v8/finance/chart/{symbol}'
        params = {
            'period1': p1, 'period2': p2,
            'interval': '1d', 'events': 'history',
            'includeAdjustedClose': 'true',
        }
        if crumb:
            params['crumb'] = crumb
        
        resp = sem.get(url, params=params, timeout=30)
        print(f'  HTTP {resp.status_code}')
        
        if resp.status_code != 200:
            txt = resp.text[:200]
            print(f'  Body: {txt}')
            
            # Try without crumb
            params2 = {k: v for k, v in params.items() if k != 'crumb'}
            resp2 = sem.get(url, params=params2, timeout=30)
            print(f'  Retry no crumb: HTTP {resp2.status_code}')
            if resp2.status_code == 200:
                resp = resp2
            else:
                continue
        
        data = resp.json()
        result = data.get('chart', {}).get('result', [])
        if not result:
            print('  No result')
            continue
        
        ts = result[0].get('timestamp', [])
        quote = result[0].get('indicators', {}).get('quote', [{}])[0]
        closes = quote.get('close', [])
        opens = quote.get('open', [])
        highs = quote.get('high', [])
        lows = quote.get('low', [])
        volumes = quote.get('volume', [])
        
        count = 0
        conn = sqlite3.connect(DB)
        for i, t in enumerate(ts):
            date_str = datetime.utcfromtimestamp(t).strftime('%Y-%m-%d')
            
            c = closes[i] if i < len(closes) and closes[i] is not None else None
            if c is None:
                continue
            
            def sv(arr, i):
                if i < len(arr) and arr[i] is not None:
                    return float(arr[i])
                return None
            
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
        conn.close()
        print(f'  Written: {count} rows')
        time.sleep(1)

# Verify
conn = sqlite3.connect(DB)
print('\n=== Verify ===')
for sym in list(TARGETS.keys()) + ['BEEF3.SA']:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')

conn.close()
print('Done!')
