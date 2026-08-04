"""直接调用 yfinance 重新拉取 JBS & Marfrig 全量数据（加延迟防限流）"""
import sys
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')

import asyncio, time
import logging
logging.basicConfig(level=logging.INFO)

DB_PATH = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'

# 只拉 JBS 和 Marfrig，跳过 Minerva（已有完整数据）
TARGET_SYMBOLS = {
    "JBSS3.SA": "JBS S.A.",
    "MRFG3.SA": "Marfrig Global Foods",
}

async def main():
    import yfinance as yf
    import sqlite3
    
    conn = sqlite3.connect(DB_PATH)
    
    for symbol, name in TARGET_SYMBOLS.items():
        try:
            print(f'Fetching {symbol} ({name})...')
            ticker = yf.Ticker(symbol)
            
            # 全量从 2020-01-01 开始
            time.sleep(3)  # 延迟避免限流
            df = ticker.history(start='2020-01-01', auto_adjust=False)
            
            if df.empty:
                print(f'  WARN: no data returned for {symbol}')
                continue
            
            print(f'  Got {len(df)} rows: {df.index[0].strftime("%Y-%m-%d")} ~ {df.index[-1].strftime("%Y-%m-%d")}')
            
            # 获取市值
            try:
                market_cap = ticker.info.get('marketCap', None)
            except Exception:
                market_cap = None
            
            count = 0
            for idx, row in df.iterrows():
                date_str = idx.strftime('%Y-%m-%d')
                try:
                    conn.execute("""
                        INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume, market_cap)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(date, symbol) DO UPDATE SET
                            symbol_name=excluded.symbol_name,
                            open=excluded.open,
                            high=excluded.high,
                            low=excluded.low,
                            close=excluded.close,
                            volume=excluded.volume,
                            market_cap=excluded.market_cap
                    """, (
                        date_str, symbol, name,
                        float(row.get('Open', 0)) if row.get('Open') else None,
                        float(row.get('High', 0)) if row.get('High') else None,
                        float(row.get('Low', 0)) if row.get('Low') else None,
                        float(row.get('Close', 0)) if row.get('Close') else None,
                        float(row.get('Volume', 0)) if row.get('Volume') else None,
                        market_cap,
                    ))
                    count += 1
                except Exception as exc:
                    print(f'  insert error {date_str}: {exc}')
            
            conn.commit()
            print(f'  Done: {count} rows inserted')
            
        except Exception as exc:
            print(f'  ERROR {symbol}: {exc}')
    
    # 验证
    for sym in TARGET_SYMBOLS:
        row = conn.execute(
            "SELECT COUNT(*), MIN(date), MAX(date) FROM b3_beef_stocks WHERE symbol=?", (sym,)
        ).fetchone()
        print(f'Verify {sym}: {row[0]} rows, {row[1]} ~ {row[2]}')
        # 最新 3 条
        rows = conn.execute(
            "SELECT date, open, high, low, close FROM b3_beef_stocks WHERE symbol=? ORDER BY date DESC LIMIT 3", (sym,)
        ).fetchall()
        for r in rows:
            print(f'  {r}')
    
    conn.close()

asyncio.run(main())
