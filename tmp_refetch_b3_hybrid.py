"""代理获取cookie+crumb，然后用cookie直连请求v8 chart API"""
import sqlite3, time, json
from datetime import datetime
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'
PROXY = 'http://127.0.0.1:17891'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0'

TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

# Step 1: Use proxy session to get cookies + crumb
print("=== Step 1: Get cookies via proxy ===")
sem_proxy = cr.Session()
sem_proxy.proxies = {'http': PROXY, 'https': PROXY}
sem_proxy.impersonate = "chrome124"
sem_proxy.headers.update({'User-Agent': UA})

r0 = sem_proxy.get('https://fc.yahoo.com/')
print(f'  fc.yahoo.com via proxy: {r0.status_code}')

# Also hit finance page for cookies
r0b = sem_proxy.get('https://finance.yahoo.com/')
print(f'  finance.yahoo.com via proxy: {r0b.status_code}')

r1 = sem_proxy.get('https://query2.finance.yahoo.com/v1/test/getcrumb')
crumb = r1.text.strip() if r1.status_code == 200 else None
print(f'  Crumb: {r1.status_code} -> {crumb}')

# Extract cookies from proxy session
cookies_dict = {}
for jar_cookie in sem_proxy.cookies.jar:
    cookies_dict[jar_cookie.name] = jar_cookie.value
print(f'  Cookies: {list(cookies_dict.keys())[:5]}... (total {len(cookies_dict)})')

# Step 2: Use cookies directly (no proxy) for chart requests
print("\n=== Step 2: Direct requests with proxy cookies ===")
sem_direct = cr.Session()
sem_direct.impersonate = "chrome124"
sem_direct.headers.update({'User-Agent': UA, 'Accept': '*/*'})
# Set cookies manually
for name, value in cookies_dict.items():
    sem_direct.cookies.set(name, value)

# Get crumb directly too  
try:
    r_direct_crumb = sem_direct.get('https://query2.finance.yahoo.com/v1/test/getcrumb')
    direct_crumb = r_direct_crumb.text.strip() if r_direct_crumb.status_code == 200 else crumb
    print(f'  Direct crumb: {r_direct_crumb.status_code} -> {direct_crumb}')
except Exception as e:
    print(f'  Direct crumb error: {e}')
    direct_crumb = crumb

crumb_to_use = direct_crumb or crumb
print(f'  Using crumb: {crumb_to_use}')

conn = sqlite3.connect(DB)

for symbol, name in TARGETS.items():
    print(f'\n--- {symbol} ({name}) ---')
    
    p1 = int(datetime(2020, 1, 1).timestamp())
    p2 = int(time.time())
    
    url = f'https://query2.finance.yahoo.com/v8/finance/chart/{symbol}'
    params = {
        'period1': p1,
        'period2': p2,
        'interval': '1d',
        'events': 'history',
        'includeAdjustedClose': 'true',
        'crumb': crumb_to_use,
    }
    
    resp = sem_direct.get(url, params=params)
    print(f'  HTTP {resp.status_code}')
    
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
    closes = quote.get('close', [])
    opens = quote.get('open', [])
    highs = quote.get('high', [])
    lows = quote.get('low', [])
    volumes = quote.get('volume', [])
    
    count = 0
    for i, t in enumerate(ts):
        date_str = datetime.utcfromtimestamp(t).strftime('%Y-%m-%d')
        
        def safe_val(arr, i):
            if i < len(arr) and arr[i] is not None:
                return float(arr[i])
            return None
        
        c = safe_val(closes, i)
        if c is None:
            continue
        
        o = safe_val(opens, i)
        h = safe_val(highs, i)
        l = safe_val(lows, i)
        v = safe_val(volumes, i)
        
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
    time.sleep(1)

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
