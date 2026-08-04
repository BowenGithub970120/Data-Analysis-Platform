"""通过环境变量代理 127.0.0.1:17891 重拉 JBS & Marfrig"""
import os, sys
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')
import sqlite3, logging
logging.basicConfig(level=logging.INFO)

os.environ['HTTP_PROXY'] = 'http://127.0.0.1:17891'
os.environ['HTTPS_PROXY'] = 'http://127.0.0.1:17891'
os.environ['NO_PROXY'] = 'localhost,127.0.0.1'

DB = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'

def main():
    import yfinance as yf
    import pandas as pd

    # yfinance 默认会用 env proxy 或系统代理
    # 有些版本不支持直接传 session，但环境变量代理能生效
    TARGETS = {"JBSS3.SA": "JBS S.A.", "MRFG3.SA": "Marfrig Global Foods"}

    conn = sqlite3.connect(DB)

    for symbol, name in TARGETS.items():
        print(f'\n=== {symbol} ({name}) ===')
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period="max", auto_adjust=False)
            print(f'  rows={len(df)}')
            if len(df) > 1:
                print(f'  range: {df.index[0].date()} ~ {df.index[-1].date()}')
        except Exception as e:
            print(f'  ERROR: {e}')
            continue

        if df is None or df.empty:
            print('  EMPTY - trying download...')
            try:
                df = yf.download(symbol, period="max", auto_adjust=False)
                print(f'  download rows={len(df)}')
            except Exception as e2:
                print(f'  download ERROR: {e2}')
                continue

        if df is None or df.empty:
            print('  STILL EMPTY')
            continue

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
                    float(row['Open']) if pd.notna(row.get('Open')) else None,
                    float(row['High']) if pd.notna(row.get('High')) else None,
                    float(row['Low']) if pd.notna(row.get('Low')) else None,
                    float(row['Close']) if pd.notna(row.get('Close')) else None,
                    float(row['Volume']) if pd.notna(row.get('Volume')) else None,
                ))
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
        rows = conn.execute(
            "SELECT date, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)
        ).fetchall()
        for r2 in rows:
            print(f'  {r2}')
    conn.close()
    print('Done!')

if __name__ == '__main__':
    import pandas as pd
    main()
