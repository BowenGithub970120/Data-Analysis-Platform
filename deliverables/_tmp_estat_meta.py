"""查看 e-Stat getMetaInfo METADATA_INF 结构。"""
import asyncio
import json
import aiohttp

APP_ID = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        for sid in ["0004037197", "0004047181"]:
            params = {"appId": APP_ID, "statsDataId": sid, "lang": "J"}
            url = f"{BASE}/getMetaInfo"
            async with session.get(url, params=params) as resp:
                data = await resp.json()
            print(f"\n===== {sid} =====")
            meta = data.get("GET_META_INFO", {}).get("METADATA_INF", {})
            print("METADATA_INF keys:", list(meta.keys()))
            print(json.dumps(meta, ensure_ascii=False)[:1500])
            await asyncio.sleep(1)


asyncio.run(main())
