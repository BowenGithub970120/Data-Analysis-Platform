"""重采 agridata 原奶价格（增量），推进至 2026-08。"""
import asyncio
import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.agridata_adapter import (
    AgridataAdapter,
    HttpClient,
)

DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_europe.db"


async def main():
    client = HttpClient(delay=2.0, max_retries=5, timeout=600)
    adapter = AgridataAdapter(client)
    result = await adapter.fetch_raw_milk_prices(DB, full_refresh=False)
    print(f"RESULT: {result}")
    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
