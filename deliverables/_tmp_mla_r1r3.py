"""探测 MLA report1/3 上游最新日期。"""
import asyncio
import aiohttp

BASE = "https://api-mlastatistics.mla.com.au"


async def probe(session, rpt_id, params, max_pages=5):
    url = f"{BASE}/report/{rpt_id}"
    all_dates = []
    for page in range(1, max_pages + 1):
        p = dict(params)
        p["page"] = page
        try:
            async with session.get(url, params=p, timeout=aiohttp.ClientTimeout(total=60)) as resp:
                if resp.status != 200:
                    return f"HTTP {resp.status} (page {page})"
                data = await resp.json()
                rows = data.get("data", [])
                if not rows:
                    break
                for df in ["calendar_date", "report_date", "result_date", "indicator_date"]:
                    if df in rows[0]:
                        all_dates.extend(r.get(df, "") for r in rows if r.get(df))
                        break
                if len(rows) < 100:
                    break
        except Exception as e:
            return f"EXC {type(e).__name__}: {str(e)[:80]}"
        await asyncio.sleep(1.5)
    if all_dates:
        return f"max={max(all_dates)} min={min(all_dates)} total={len(all_dates)}"
    return "no dates"


async def main():
    async with aiohttp.ClientSession() as session:
        # report1 exports
        r1 = await probe(session, 1, {"fromDate": "2026-01-01", "toDate": "2026-08-26"})
        print(f"report1: {r1}")
        # report3 slaughter/prod
        r3 = await probe(session, 3, {"fromDate": "2026-01-01", "toDate": "2026-08-26"})
        print(f"report3: {r3}")


asyncio.run(main())
