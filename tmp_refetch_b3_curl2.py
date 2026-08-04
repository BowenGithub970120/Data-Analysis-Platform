"""curl_cffi + 代理 127.0.0.1:17891，先取 crumb/cookie 再调 v7 download API"""
import sys, json, sqlite3, time
from datetime import datetime
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'
PROXY = 'http://127.0.0.1:17891'

def get_crumb_and_cookies():
    """从 Yahoo 页面获取 crumb + cookies"""
    url = 'https://fc.yahoo.com/'
    resp = cr.get(url, proxy=PROXY, impersonate="chrome120",
                  headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/125.0.0.0'})
    print(f'  Cookie endpoint: {resp.status_code}')
    
    # Get cookies
    cookies_dict = {c.name: c.value for c in resp.cookies}
    
    # Get crumb
    url2 = 'https://query2.finance.yahoo.com/v1/test/getcrumb'
    resp2 = cr.get(url2, proxy=PROXY, impersonate="chrome120",
                   cookies=cookies_dict,
                   headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/125.0.0.0'})
    print(f'  Crumb endpoint: {resp2.status_code}, body: {resp2.text[:100]}')
    crumb = resp2.text.strip() if resp2.status_code == 200 else None
    
    return cookies_dict, crumb


def download_csv(symbol, cookies, crumb):
    """通过 v7 download 端点下载 CSV"""
    p1 = int(datetime(2020, 1, 1).timestamp())
    p2 = int(time.time())
    url = f'https://query1.finance.yahoo.com/v7/finance/download/{symbol}'
    params = {
        'period1': str(p1),
        'period2': str(p2),
        'interval': '1d',
        'events': 'history',
        'crumb': crumb,
    }
    resp = cr.get(url, params=params, cookies=cookies, proxy=PROXY, 
                  impersonate="chrome120",
                  headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/125.0.0.0'})
    
    if resp.status_code != 200:
        print(f'  HTTP {resp.status_code}: {resp.text[:300]}')
        return None
    
    lines = resp.text.strip().split('\n')
    if len(lines) < 2:
        return None
    
    # Parse CSV: Date,Open,High,Low,Close,Adj Close,Volume
    rows = []
    for line in lines[1:]:
        parts = line.split(',')
        if len(parts) < 7:
            continue
        date_str, o, h, l, c, adj, v = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5], parts[6]
        try:
            o_f = float(o) if o and o != 'null' else None
            h_f = float(h) if h and h != 'null' else None  
            l_f = float(l) if l and l != 'null' else None
            c_f = float(c) if c and c != 'null' else None
            v_f = float(v) if v and v != 'null' and v != '0' else None
        except ValueError:
            continue
        if all(x is None for x in [o_f, h_f, l_f, c_f]):
            continue
        rows.append((date_str, o_f, h_f, l_f, c_f, v_f))
    
    return rows


print("=== Step 1: Get crumb + cookies ===")
cookies, crumb = get_crumb_and_cookies()
if not crumb:
    print("FAILED to get crumb")
    exit(1)

print(f"\n=== Step 2: Download stocks ===")
TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

conn = sqlite3.connect(DB)

for symbol, name in TARGETS.items():
    print(f'\n--- {symbol} ({name}) ---')
    rows = download_csv(symbol, cookies, crumb)
    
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
