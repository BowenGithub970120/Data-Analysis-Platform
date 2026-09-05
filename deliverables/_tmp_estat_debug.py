import asyncio
import aiohttp

BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"
APP_ID = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
PROXY = "http://127.0.0.1:17891"


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        params = {
            "appId": APP_ID,
            "searchWord": "畜産物流通調査",
            "statsField": "04",
            "limit": 5,
            "lang": "J",
        }
        async with session.get(f"{BASE}/getStatsList", params=params, proxy=PROXY) as resp:
            print("status:", resp.status)
            text = await resp.text()
            print(text[:3000])


asyncio.run(main())
