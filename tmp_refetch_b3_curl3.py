"""curl_cffi + 代理 127.0.0.1:17891，直接调 Yahoo v7 download"""
import sqlite3, time, csv, io
from datetime import datetime
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'
PROXY = 'http://127.0.0.1:17891'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36'

TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

conn = sqlite3.connect(DB)

for symbol, name in TARGETS.items():
    print(f'\n=== {symbol} ({name}) ===')
    
    # Use Yahoo v7 download CSV endpoint directly with proxy
    p1 = int(datetime(2020, 1, 1).timestamp())
    p2 = int(time.time())
    url = f'https://query1.finance.yahoo.com/v7/finance/download/{symbol}'
    params = {
        'period1': str(p1),
        'period2': str(p2),
        'interval': '1d',
        'events': 'history',
        'includeAdjustedClose': 'true',
    }
    
    try:
        resp = cr.get(url, params=params, proxy=PROXY, impersonate="chrome120",
                      headers={'User-Agent': UA, 'Accept': '*/*'})
    except Exception as e:
        print(f'  Request error: {e}')
        continue
    
    print(f'  HTTP {resp.status_code}')
    
    if resp.status_code != 200:
        print(f'  Body: {resp.text[:300]}')
        continue
    
    reader = csv.DictReader(io.StringIO(resp.text))
    rows = [(row['Date'], 
             float(row['Open']) if row.get('Open') and row['Open'] != 'null' else None,
             float(row['High']) if row.get('High') and row['High'] != 'null' else None,
             float(row['Low']) if row.get('Low') and row['Low'] != 'null' else None,
             float(row['Close']) if row.get('Close') and row['Close'] != 'null' else None,
             float(row['Volume']) if row.get('Volume') and row['Volume'] != 'null' else None)
            for row in reader 
            if row.get('Close') and row['Close'] != 'null']
    
    if not rows:
        print('  No valid rows')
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
