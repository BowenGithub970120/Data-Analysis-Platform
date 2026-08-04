"""yfinance download+session 批量拉取，一次性两个 ticker"""
import sys
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')
import sqlite3, time, logging
logging.basicConfig(level=logging.INFO)

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'

def main():
    import yfinance as yf
    import requests

    TARGETS = ["JBSS3.SA", "MRFG3.SA"]
    NAME_MAP = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}
    
    # yfinance 内部会用 yf.download 的方式
    print("Downloading JBSS3.SA + MRFG3.SA together...")
    df = yf.download(TARGETS, period="max", auto_adjust=False, progress=True, group_by='ticker')
    
    if df is None or df.empty:
        print("Bulk download returned empty, trying individual with delays...")
        for symbol in TARGETS:
            print(f"  {symbol}...")
            try:
                t = yf.Ticker(symbol)
                df2 = t.history(period="max")
                print(f"    rows={len(df2) if df2 is not None else 0}")
            except Exception as e:
                print(f"    error: {e}")
            time.sleep(10)
        return
    
    print(f"Downloaded: {len(df)} rows, columns: {list(df.columns)[:10]}")
    
    # Multi-index columns: (symbol, field) or flat
    conn = sqlite3.connect(DB)
    
    for symbol in TARGETS:
        name = NAME_MAP[symbol]
        
        # Extract this symbol's data
        if isinstance(df.columns, pd.MultiIndex):
            try:
                sym_df = df.xs(symbol, axis=1, level=0).copy()
            except KeyError:
                print(f"  {symbol}: not found in multi-index columns, trying flat")
                continue
        else:
            sym_df = df.copy()
        
        sym_df = sym_df.dropna(subset=['Close']).copy()
        if sym_df.empty:
            print(f"  {symbol}: no valid data")
            continue
        
        print(f"  {symbol}: {len(sym_df)} rows, {sym_df.index[0]} ~ {sym_df.index[-1]}")
        
        count = 0
        for idx, row in sym_df.iterrows():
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
                    float(row['Open']) if pd.notna(row.get('Open')) else None,
                    float(row['High']) if pd.notna(row.get('High')) else None,
                    float(row['Low']) if pd.notna(row.get('Low')) else None,
                    float(row['Close']) if pd.notna(row.get('Close')) else None,
                    float(row['Volume']) if pd.notna(row.get('Volume')) else None,
                ))
                count += 1
            except Exception as exc:
                print(f'    insert err {date_str}: {exc}')
        
        conn.commit()
        print(f"    Written {count} rows")
    
    # Verify
    print("\n=== Verify ===")
    for sym in TARGETS:
        r = conn.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)).fetchone()
        print(f'{sym}: {r[0]} rows, {r[1]} ~ {r[2]}')
        rows = conn.execute("SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)).fetchall()
        for r2 in rows:
            print(f'  {r2}')
    
    conn.close()
    print('Done!')

if __name__ == '__main__':
    import pandas as pd
    main()
