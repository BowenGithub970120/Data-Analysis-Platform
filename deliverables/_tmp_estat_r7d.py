import asyncio
import aiohttp

BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"
APP_ID = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
PROXY = "http://127.0.0.1:17891"


async def search(session, keyword, limit=50, start=1):
    params = {
        "appId": APP_ID,
        "searchWord": keyword,
        "statsField": "04",
        "limit": limit,
        "startPosition": start,
        "lang": "J",
    }
    async with session.get(f"{BASE}/getStatsList", params=params, proxy=PROXY) as resp:
        if resp.status != 200:
            print(f"[{keyword}] HTTP {resp.status}")
            return []
        data = await resp.json()
        infos = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {}).get("TABLE_INF", [])
        if isinstance(infos, dict):
            infos = [infos]
        return infos


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        for kw in ["畜産物流通調査 確報 令和6年", "畜産物流通調査 確報 令和5年", "畜産物流通調査 確報"]:
            print(f"\n===== 搜索: {kw} =====")
            infos = await search(session, kw, limit=30)
            for t in infos:
                title = t.get("STATISTICS_NAME", "")
                title2 = (t.get("TITLE") or {}).get("$", "") if isinstance(t.get("TITLE"), dict) else ""
                upd = t.get("UPDATED_DATE", "")
                print(f"  id={t.get('@id')} | upd={upd} | {title} | {title2[:60]}")
            await asyncio.sleep(1)


asyncio.run(main())
