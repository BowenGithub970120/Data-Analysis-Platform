"""Quick test for BDI collector."""
import asyncio
import sys

sys.path.insert(0, '.')

from backend.db.async_engine import get_async_db
from backend.src.apps.shipping.infrastructure.collectors.bdi import BdiCollector
from backend.src.apps.shipping.infrastructure.repositories import SqlShippingRepository


async def main():
    async for session in get_async_db('shipping_freight'):
        repo = SqlShippingRepository(session)
        collector = BdiCollector(repo)
        print(f'collector type: {type(collector).__name__}')
        
        data = await collector.fetch()
        print(f'BDI fetch: {len(data)} records')
        for d in data[:5]:
            print(f'  {d}')
        if len(data) > 5:
            print(f'  ... +{len(data)-5} more')

asyncio.run(main())
