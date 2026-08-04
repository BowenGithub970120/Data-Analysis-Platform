"""直接调用 yfinance 重新拉取 JBS & Marfrig 全量数据"""
import sys
sys.path.insert(0, r'C:\Users\Scarcity\Desktop\Data-analysis\backend')

import asyncio
import logging
logging.basicConfig(level=logging.INFO)

DB_PATH = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db'

async def main():
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.b3_beef_stocks_adapter import fetch_b3_beef_stocks
    result = await fetch_b3_beef_stocks(DB_PATH, full_refresh=True)
    print(f"Result: {result}")

asyncio.run(main())
