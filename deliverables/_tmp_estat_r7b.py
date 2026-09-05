import asyncio
import aiohttp

BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"
APP_ID = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
PROXY = "http://127.0.0.1:17891"


async def search_all(session, keyword, limit=100):
    """分页拉取全部搜索结果。"""
    results = []
    start = 1
    while start <= limit:
        params = {
            "appId": APP_ID,
            "searchWord": keyword,
            "statsField": "04",
            "limit": 50,
            "startPosition": start,
            "lang": "J",
        }
        async with session.get(f"{BASE}/getStatsList", params=params, proxy=PROXY) as resp:
            if resp.status != 200:
                print(f"[{keyword}] HTTP {resp.status}")
                break
            data = await resp.json()
            infos = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {}).get("TABLE_INF", [])
            if isinstance(infos, dict):
                infos = [infos]
            if not infos:
                break
            results.extend(infos)
            nxt = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {}).get("RESULT_INF", {}).get("NEXT_KEY")
            if not nxt:
                break
            start = int(nxt)
        await asyncio.sleep(0.5)
    return results


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        infos = await search_all(session, "畜産物流通調査 確報", limit=200)
        print(f"total results: {len(infos)}")
        # 筛选 令和7年 / 令和6年 相关
        for t in infos:
            title = t.get("STATISTICS_NAME", "")
            title2 = (t.get("TITLE") or {}).get("$", "") if isinstance(t.get("TITLE"), dict) else ""
            if "令和7年" in title or "令和7年" in title2 or "令和6年" in title or "令和6年" in title2:
                sid = t.get("@id", "")
                upd = t.get("UPDATED_DATE", "")
                print(f"  id={sid} | updated={upd} | {title} | {title2}")


asyncio.run(main())
