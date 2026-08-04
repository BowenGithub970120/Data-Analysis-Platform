"""yfinance 重试 + 更长间隔"""
import sys, time, random
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')
import sqlite3, logging
logging.basicConfig(level=logging.INFO)

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'

TARGETS = {
    "JBSS3.SA": "JBS S.A.",
    "MRFG3.SA": "Marfrig Global Foods",
}

def fetch_with_retry(symbol, name, max_retries=5):
    import yfinance as yf
    for attempt in range(1, max_retries + 1):
        try:
            wait = random.uniform(10, 20) + attempt * 5
            print(f"  Attempt {attempt}/{max_retries} for {symbol}, waiting {wait:.0f}s...")
            time.sleep(wait)
            
            ticker = yf.Ticker(symbol)
            df = ticker.history(period="max", auto_adjust=False)
            
            if hasattr(df, 'empty') and df.empty:
                print(f"  Empty response, retry...")
                continue
            if len(df) < 50:
                print(f"  Only {len(df)} rows, suspicious, retry...")
                continue
                
            return df
        except Exception as e:
            err = str(e)
            if "Rate limited" in err or "Too Many Requests" in err:
                print(f"  Rate limited, retry in {wait}s...")
                continue
            else:
                print(f"  Error: {e}")
                return None
    return None

conn = sqlite3.connect(DB)

for symbol, name in TARGETS.items():
    print(f'\n=== Fetching {symbol} ({name}) ===')
    df = fetch_with_retry(symbol, name)
    if df is None or df.empty:
        print(f'  FAILED: no data')
        continue
    
    print(f'  OK: {len(df)} rows, {df.index[0].date()} ~ {df.index[-1].date()}')
    
    try:
        ticker = __import__('yfinance').Ticker(symbol)
        market_cap = ticker.info.get('marketCap', None)
    except:
        market_cap = None

    count = 0
    for idx, row in df.iterrows():
        date_str = idx.strftime('%Y-%m-%d')
        try:
            conn.execute("""
                INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume, market_cap)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date, symbol) DO UPDATE SET
                    symbol_name=excluded.symbol_name, open=excluded.open,
                    high=excluded.high, low=excluded.low, close=excluded.close,
                    volume=excluded.volume, market_cap=excluded.market_cap
            """, (
                date_str, symbol, name,
                float(row.get('Open')) if pd.notna(row.get('Open')) else None,
                float(row.get('High')) if pd.notna(row.get('High')) else None,
                float(row.get('Low')) if pd.notna(row.get('Low')) else None,
                float(row.get('Close')) if pd.notna(row.get('Close')) else None,
                float(row.get('Volume')) if pd.notna(row.get('Volume')) else None,
                market_cap,
            ))
            count += 1
        except Exception as exc:
            print(f'  insert err {date_str}: {exc}')
    
    conn.commit()
    print(f'  Done: {count} rows written')

# verify
print('\n=== Verify ===')
import pandas as pd
for sym in TARGETS:
    r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
    print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
    rows = conn.execute("SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)).fetchall()
    for r2 in rows:
        print(f'  {r2}')

conn.close()
print('Done!')
