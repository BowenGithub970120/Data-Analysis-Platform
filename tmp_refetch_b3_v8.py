"""wait-and-retry：循环重试直到 Yahoo 限流解除"""
import sys, time, sqlite3, random
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_brazil.db'
TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

import yfinance as yf
import pandas as pd

conn = sqlite3.connect(DB)
tbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master").fetchall()]
has = 'b3_beef_stocks' in tbls
print(f"DB ok, has b3_beef_stocks={has}")

if not has:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS b3_beef_stocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL, symbol TEXT NOT NULL, symbol_name TEXT,
            open REAL, high REAL, low REAL, close REAL, volume REAL, market_cap REAL,
            UNIQUE(date, symbol)
        )
    """)
    conn.commit()
    print("Created b3_beef_stocks table")

for symbol, name in TARGETS.items():
    existing = conn.execute("SELECT COUNT(*) FROM b3_beef_stocks WHERE symbol=?", (symbol,)).fetchone()[0]
    if existing > 500:
        print(f'{symbol}: already has {existing} rows, skip')
        continue
    
    print(f'\n=== {symbol} ({name}) ===')
    
    success = False
    for attempt in range(1, 21):
        wait = 15 * attempt + random.uniform(3, 10)
        print(f'  Attempt {attempt}/21, waiting {wait:.0f}s...')
        sys.stdout.flush()
        time.sleep(wait)
        
        try:
            t = yf.Ticker(symbol)
            df = t.history(period="max", auto_adjust=False)
            
            if df is None or df.empty:
                print(f'  Empty')
                continue
            
            rows = len(df)
            if rows < 200:
                print(f'  Only {rows} rows, suspicious')
                continue
            
            print(f'  OK! {rows} rows, {df.index[0].date()} ~ {df.index[-1].date()}')
            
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
                except:
                    pass
            
            conn.commit()
            print(f'  Written: {count}')
            success = True
            break
            
        except Exception as e:
            if 'Rate' in str(e):
                continue
            print(f'  Err: {str(e)[:80]}')
            continue
    
    if not success:
        print(f'  FAILED')

print('\n=== Verify ===')
for sym in list(TARGETS.keys()) + ['BEEF3.SA']:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')

conn.close()
print('Done!')
