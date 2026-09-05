"""探测 MLA report 3/5/10 API 真正最新数据日期。"""
import asyncio
import aiohttp

BASE = "https://api-mlastatistics.mla.com.au"


async def probe(session, report_id, params):
    url = f"{BASE}/report/{report_id}"
    try:
        async with session.get(url, params={**params, "page": 1}) as resp:
            if resp.status != 200:
                return f"HTTP {resp.status}"
            d = await resp.json()
            data = d.get("data", [])
            dates = sorted({
                str(x.get("result_date") or x.get("report_date") or x.get("indicator_date") or x.get("calendar_date") or "")
                for x in data
            })
            return f"rows={len(data)} latest={dates[-3:] if dates else 'NONE'}"
    except Exception as e:
        return f"ERR {e}"


async def main():
    timeout = aiohttp.ClientTimeout(total=40)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        # report3 屠宰产量
        r3 = await probe(session, 3, {"fromDate": "2025-11-01", "toDate": "2026-08-26"})
        print(f"report3 slaughter_prod: {r3}")
        await asyncio.sleep(1.5)
        # report5 指标价格 - 需要 indicatorID，试一个
        r5 = await probe(session, 5, {"indicatorID": "1", "fromDate": "2025-11-01", "toDate": "2026-08-26"})
        print(f"report5 indicator 1: {r5}")
        await asyncio.sleep(1.5)
        # report10 NLRS 屠宰
        r10 = await probe(session, 10, {"stateID": "NSW", "species": "Cattle", "fromDate": "2025-11-01", "toDate": "2026-08-26"})
        print(f"report10 NSW Cattle: {r10}")


if __name__ == "__main__":
    asyncio.run(main())