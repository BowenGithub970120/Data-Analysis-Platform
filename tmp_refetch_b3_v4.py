"""yfinance 换策略：批量下载 + Session + User-Agent"""
import sys, time
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')
import sqlite3, logging
logging.basicConfig(level=logging.INFO)

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'

def main():
    import yfinance as yf
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    })
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retry))
    
    TARGETS = ["JBSS3.SA", "MRFG3.SA"]
    
    print("Trying batch download with custom session...")
    
    # Batch download approach
    for symbol in TARGETS:
        print(f"\nDownloading {symbol}...")
        time.sleep(5)
        
        ticker = yf.Ticker(symbol, session=session)
        # Don't try info, just history
        df = ticker.history(period="max", auto_adjust=False)
        
        if df is None or df.empty:
            print(f"  Empty, trying yf.download...")
            time.sleep(5)
            df = yf.download(symbol, period="max", auto_adjust=False, session=session, progress=False)
        
        if df is None or df.empty:
            print(f"  Still empty, skip")
            continue
            
        print(f"  Got {len(df)} rows: {df.index[0]} ~ {df.index[-1]}")
        
        conn = sqlite3.connect(DB)
        name_map = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}
        name = name_map[symbol]
        
        count = 0
        for idx, row in df.iterrows():
            date_str = idx.strftime('%Y-%m-%d')
            try:
                conn.execute("""
                    INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(date, symbol) DO UPDATE SET
                        symbol_name=excluded.symbol_name, open=excluded.open,
                        high=excluded.high, low=excluded.low, close=excluded.close,
                        volume=excluded.volume
                """, (
                    date_str, symbol, name,
                    float(row['Open']) if pd.notna(row['Open']) else None,
                    float(row['High']) if pd.notna(row['High']) else None,
                    float(row['Low']) if pd.notna(row['Low']) else None,
                    float(row['Close']) if pd.notna(row['Close']) else None,
                    float(row['Volume']) if pd.notna(row['Volume']) else None,
                ))
                count += 1
            except Exception as exc:
                print(f'  insert err {date_str}: {exc}')
        
        conn.commit()
        conn.close()
        print(f"  Written {count} rows")

    # Verify
    conn = sqlite3.connect(DB)
    print("\n=== Verify ===")
    for sym in TARGETS:
        r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
        print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
        rows = conn.execute("SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)).fetchall()
        for r2 in rows:
            print(f'  {r2}')
    conn.close()

if __name__ == '__main__':
    import pandas as pd
    main()
