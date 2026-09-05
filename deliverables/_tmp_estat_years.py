"""精确搜索 e-Stat 畜産物流通 确报的各年度表，看 R7(2025) 是否已发布 + R6 表 ID 有效性。"""
import asyncio
import aiohttp

APP_ID = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"


async def search(session, keyword, limit=50):
    params = {"appId": APP_ID, "searchWord": keyword, "statsField": "04", "limit": limit, "lang": "J"}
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
        for kw in ["と畜", "畜産物流通調査", "と畜統計"]:
            infos = await search(session, kw, 50)
            print(f"\n===== '{kw}': total={len(infos)} =====")
            years = {}
            for t in infos:
                name = t.get("STATISTICS_NAME", "")
                sid = t.get("@id", "")
                # 提取年号
                import re
                era = re.search(r"(令和|平成|昭和)(\d+|元)年", name)
                tag = era.group(0) if era else "?"
                is_rsla = "と畜" in name or "畜産物流通" in name
                if sid in ("0004037204", "0004037205", "0004037197", "0004037198"):
                    print(f"  [R6 configured] {sid} | {name}")
                tag2 = f"{tag}{'[畜産物流通]' if is_rsla else ''}"
                years.setdefault(tag2, []).append(sid[:8])
            for k, v in sorted(years.items()):
                print(f"  {k}: {len(v)} tables, e.g. {v[:3]}")
            await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())