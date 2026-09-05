"""精确搜索 R7 年度统计表。"""
import asyncio
import aiohttp

APP_ID = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"


async def search(session, keyword, limit=30, extra=None):
    params = {"appId": APP_ID, "searchWord": keyword, "statsField": "04", "limit": limit, "lang": "J"}
    if extra:
        params.update(extra)
    async with session.get(f"{BASE}/getStatsList", params=params, timeout=60) as resp:
        data = await resp.json()
        inf = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {})
        infos = inf.get("TABLE_INF", [])
        if isinstance(infos, dict):
            infos = [infos]
        return infos


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tests = [
            ("令和7年畜産物流通統計", None),
            ("令和7年", None),
            ("畜産物流通統計", None),
            ("畜産物流通調査 令和7", None),
        ]
        for kw, extra in tests:
            infos = await search(session, kw, 30, extra)
            r7 = [t for t in infos if "令和7" in t.get("STATISTICS_NAME", "")]
            print(f"=== '{kw}': total={len(infos)} R7={len(r7)} ===")
            for t in r7:
                print(f"  {t.get('@id')} | TLS={t.get('TITLE',{}).get('$')} | {t.get('STATISTICS_NAME')}")
            await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())