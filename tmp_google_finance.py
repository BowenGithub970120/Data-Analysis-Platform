"""试 Google Finance 爬取 JBS/Marfrig 历史价格"""
import sqlite3, time, json, csv, io
from datetime import datetime
from curl_cffi import requests as cr

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'

# Google Finance uses: BVMF:JBSS3, BVMF:MRFG3
TARGETS = {
    "BVMF:JBSS3": ("JBSS3.SA", "JBS S.A."),
    "BVMF:MRFG3": ("BVMF:MRFG3", "Marfrig Global Foods"),  # Marfrig ticker on B3
}

print("=== Trying Google Finance ===")
for gf_ticker, (b3_sym, name) in TARGETS.items():
    print(f'\n{gf_ticker} ({name})...')
    
    # Google Finance historical download
    url = f'https://www.google.com/finance/historical?q={gf_ticker}&output=csv'
    try:
        r = cr.get(url, headers={'User-Agent': UA, 'Accept': 'text/csv'}, 
                   impersonate='chrome124', timeout=15)
        print(f'  HTTP {r.status_code}, len={len(r.text)}')
        
        if r.status_code == 200 and len(r.text) > 100:
            # Parse CSV
            reader = csv.reader(io.StringIO(r.text))
            headers = next(reader, None)
            print(f'  Headers: {headers}')
            
            conn = sqlite3.connect(DB)
            count = 0
            for row in reader:
                if len(row) < 5:
                    continue
                try:
                    # Format: Date,Open,High,Low,Close,Volume
                    date_str = row[0]
                    o, h, l, c, v = None, None, None, None, None, None
                    if len(row) >= 5:
                        try: o = float(row[1].replace(',','')) if row[1] else None
                        except: pass
                        try: h = float(row[2].replace(',','')) if row[2] else None
                        except: pass
                        try: l = float(row[3].replace(',','')) if row[3] else None
                        except: pass
                        try: c = float(row[4].replace(',','')) if row[4] else None
                        except: pass
                    if len(row) >= 6:
                        try: v = float(row[5].replace(',','')) if row[5] else None
                        except: pass
                    
                    if c is None:
                        continue
                    
                    conn.execute("""
                        INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(date, symbol) DO UPDATE SET
                            symbol_name=excluded.symbol_name, open=excluded.open,
                            high=excluded.high, low=excluded.low, close=excluded.close,
                            volume=excluded.volume
                    """, (date_str, b3_sym, name, o, h, l, c, v))
                    count += 1
                except Exception as e:
                    pass
            
            conn.commit()
            conn.close()
            print(f'  Written: {count}')
        else:
            print(f'  No data')
    except Exception as e:
        print(f'  Error: {e}')
    
    time.sleep(2)

# Verify
conn = sqlite3.connect(DB)
print('\n=== Verify ===')
for sym in ["JBSS3.SA", "MRFG3.SA", "BEEF3.SA"]:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
conn.close()
print('Done!')
