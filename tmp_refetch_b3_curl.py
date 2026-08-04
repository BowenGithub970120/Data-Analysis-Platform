"""通过代理 127.0.0.1:17891 + curl_cffi 直接请求 Yahoo Finance API"""
import sys, json, sqlite3
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'

from curl_cffi import requests as cr
from datetime import datetime
import time

PROXY_URL = 'http://127.0.0.1:17891'

def fetch_yahoo_history(symbol, proxy=PROXY_URL):
    """直接调 Yahoo v8 chart API 绕过 yfinance"""
    url = f'https://query2.finance.yahoo.com/v8/finance/chart/{symbol}'
    params = {
        'period1': '1577836800',  # 2020-01-01
        'period2': str(int(time.time())),
        'interval': '1d',
        'events': 'history',
        'includeAdjustedClose': 'true'
    }
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Accept': '*/*',
    }
    
    resp = cr.get(url, params=params, headers=headers, 
                  proxy=proxy, impersonate="chrome120")
    
    if resp.status_code != 200:
        print(f'  HTTP {resp.status_code}: {resp.text[:200]}')
        return None
    
    data = resp.json()
    result = data.get('chart', {}).get('result', [])
    if not result:
        print(f'  No result in response')
        return None
    
    meta = result[0].get('meta', {})
    timestamps = result[0].get('timestamp', [])
    indicators = result[0].get('indicators', {})
    quote = indicators.get('quote', [{}])[0]
    
    opens = quote.get('open', [])
    highs = quote.get('high', [])
    lows = quote.get('low', [])
    closes = quote.get('close', [])
    volumes = quote.get('volume', [])
    
    rows = []
    for i, ts in enumerate(timestamps):
        date_str = datetime.utcfromtimestamp(ts).strftime('%Y-%m-%d')
        o = opens[i] if i < len(opens) else None
        h = highs[i] if i < len(highs) else None
        l = lows[i] if i < len(lows) else None
        c = closes[i] if i < len(closes) else None
        v = volumes[i] if i < len(volumes) else None
        # skip all-None rows
        if o is None and c is None and h is None and l is None:
            continue
        rows.append((date_str, o, h, l, c, v))
    
    return rows


TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}
conn = sqlite3.connect(DB)

for symbol, name in TARGETS.items():
    print(f'\n=== {symbol} ({name}) ===')
    rows = fetch_yahoo_history(symbol)
    
    if not rows:
        print('  FAILED')
        continue
    
    print(f'  Got {len(rows)} rows: {rows[0][0]} ~ {rows[-1][0]}')
    
    count = 0
    for date_str, o, h, l, c, v in rows:
        try:
            conn.execute("""
                INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date, symbol) DO UPDATE SET
                    symbol_name=excluded.symbol_name, open=excluded.open,
                    high=excluded.high, low=excluded.low, close=excluded.close,
                    volume=excluded.volume
            """, (date_str, symbol, name, o, h, l, c, v))
            count += 1
        except Exception as exc:
            print(f'  insert err {date_str}: {exc}')
    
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
    rows2 = conn.execute(
        "SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)
    ).fetchall()
    for r2 in rows2:
        print(f'  {r2}')

conn.close()
print('Done!')
