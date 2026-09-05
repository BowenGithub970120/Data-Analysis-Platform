"""搜索 e-Stat API 中 R7（令和7年=2025）畜産物流通調査 確報 表是否已发布。"""
import asyncio
import aiohttp

APP_ID = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"


def _get_val(v):
    if isinstance(v, dict):
        return v.get("$", "")
    if isinstance(v, list):
        return " ".join(str(_get_val(x)) for x in v)
    return str(v)


async def search(session, keyword, limit=30):
    params = {
        "appId": APP_ID,
        "searchWord": keyword,
        "statsField": "04",
        "limit": str(limit),
        "lang": "J",
    }
    url = f"{BASE}/getStatsList"
    async with session.get(url, params=params) as resp:
        return await resp.json()


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        for kw in ["畜産物流通調査 確報", "畜産統計調査 確報"]:
            print(f"\n===== 搜索: {kw} =====")
            try:
                data = await search(session, kw)
                inf = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {})
                results = inf.get("TABLE_INF", [])
                if isinstance(results, dict):
                    results = [results]
                print(f"结果数: {len(results)}")
                for t in results[:30]:
                    if isinstance(t, str):
                        print(f"  STR: {t[:80]}")
                        continue
                    sid = _get_val(t.get("@id"))
                    title = _get_val(t.get("TITLE"))
                    stat_name = _get_val(t.get("STAT_NAME"))
                    survey = _get_val(t.get("SURVEY_DATE"))
                    updated = _get_val(t.get("UPDATED"))
                    print(f"  {sid} | {stat_name} | {title[:60]} | survey={survey} | upd={updated}")
            except Exception as e:
                print(f"  ERR: {e}")
            await asyncio.sleep(1)


asyncio.run(main())
