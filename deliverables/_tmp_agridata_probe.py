"""探测 EU Agridata rawMilk/prices 端点是否有 8 月新数据。"""
import asyncio
import json
import aiohttp


async def probe():
    url = "https://api.tech.ec.europa.eu/agrifood/api/rawMilk/prices"
    params = {"page": 0, "beginDate": "01/07/2026", "endDate": "03/09/2026"}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        try:
            async with session.get(url, params=params) as resp:
                print(f"HTTP {resp.status}")
                if resp.status != 200:
                    text = await resp.text()
                    print(text[:500])
                    return
                data = await resp.json()
                if isinstance(data, list):
                    rows = data
                else:
                    rows = data.get("data") or data.get("content") or []
                print(f"rows={len(rows)}")
                if rows:
                    dates = sorted({r.get("beginDate") for r in rows})
                    print(f"beginDates: {dates[:5]} ... {dates[-5:]}")
                    if isinstance(data, dict):
                        print(f"total={data.get('total') or data.get('totalElements')}")
                    print("sample:", json.dumps(rows[-1], ensure_ascii=False)[:300])
        except Exception as e:
            print(f"EXC {type(e).__name__}: {e}")


asyncio.run(probe())
