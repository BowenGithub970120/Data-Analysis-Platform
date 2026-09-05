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
        # 1. 验证 R6 表 0004037204 是否可搜到
        print("===== 验证 R6 表 0004037204 =====")
        infos = await search(session, "0004037204", limit=10)
        for t in infos:
            print(f"  id={t.get('@id')} | {t.get('STATISTICS_NAME','')}")
        await asyncio.sleep(1)

        # 2. 搜索 令和7年 畜産物流通
        print("\n===== 搜索: 畜産物流通 令和7年 =====")
        infos = await search(session, "畜産物流通 令和7年", limit=50)
        for t in infos:
            title = t.get("STATISTICS_NAME", "")
            title2 = (t.get("TITLE") or {}).get("$", "") if isinstance(t.get("TITLE"), dict) else ""
            print(f"  id={t.get('@id')} | {title} | {title2}")
        await asyncio.sleep(1)

        # 3. 搜索 と畜頭数 令和7年
        print("\n===== 搜索: と畜頭数 令和7年 =====")
        infos = await search(session, "と畜頭数 令和7年", limit=50)
        for t in infos:
            title = t.get("STATISTICS_NAME", "")
            title2 = (t.get("TITLE") or {}).get("$", "") if isinstance(t.get("TITLE"), dict) else ""
            print(f"  id={t.get('@id')} | {title} | {title2}")


asyncio.run(main())
