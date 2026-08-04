"""wait-and-retry：循环试直到成功"""
import sys, os, time, sqlite3, random
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')
import logging
logging.basicConfig(level=logging.WARNING)

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'
TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

import yfinance as yf
import pandas as pd

conn = sqlite3.connect(DB)

for symbol, name in TARGETS.items():
    # Check if already has decent data
    existing = conn.execute("SELECT COUNT(*) FROM b3_beef_stocks WHERE symbol=?", (symbol,)).fetchone()[0]
    if existing > 500:
        print(f'{symbol}: already has {existing} rows, skip')
        continue
    
    print(f'\n{symbol} ({name}): attempting...')
    
    success = False
    for attempt in range(1, 31):
        # Varying wait: 10s * attempt + jitter
        wait = 10 * attempt + random.uniform(3, 8)
        print(f'  Attempt {attempt}/30, waiting {wait:.0f}s...')
        time.sleep(wait)
        
        try:
            t = yf.Ticker(symbol)
            df = t.history(period="max", auto_adjust=False)
            
            if df is None or df.empty:
                print(f'  Empty response')
                continue
            
            rows = len(df)
            if rows < 300:
                print(f'  Only {rows} rows, suspicious, retry')
                continue
            
            # Success!
            print(f'  OK: {rows} rows, {df.index[0].date()} ~ {df.index[-1].date()}')
            
            count = 0
            for idx, row in df.iterrows():
                date_str = idx.strftime('%Y-%m-%d')
                def s(v):
                    return float(v) if pd.notna(v) else None
                try:
                    conn.execute("""
                        INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(date, symbol) DO UPDATE SET
                            symbol_name=excluded.symbol_name, open=excluded.open,
                            high=excluded.high, low=excluded.low, close=excluded.close,
                            volume=excluded.volume
                    """, (date_str, symbol, name, s(row.Open), s(row.High), s(row.Low), s(row.Close), s(row.Volume)))
                    count += 1
                except Exception:
                    pass
            
            conn.commit()
            print(f'  Written: {count} rows')
            success = True
            break
            
        except Exception as e:
            err = str(e)
            if 'Rate limited' in err or 'Too Many' in err:
                continue
            print(f'  Error: {err[:100]}')
            continue
    
    if not success:
        print(f'  FAILED after 30 attempts')

print('\n=== Verify ===')
for sym in ["JBSS3.SA", "MRFG3.SA", "BEEF3.SA"]:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
    rows2 = conn.execute("SELECT date, open, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)).fetchall()
    for r2 in rows2:
        print(f'  {r2}')

conn.close()
print('Done!')
