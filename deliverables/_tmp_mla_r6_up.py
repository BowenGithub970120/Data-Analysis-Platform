"""探测 MLA report6 上游完整最新日期（多页）。"""
import asyncio
import aiohttp
from datetime import date, timedelta

BASE = "https://api-mlastatistics.mla.com.au"
DELAY = 1.5


async def probe(session, rpt_id, params, max_pages=5):
    url = f"{BASE}/report/{rpt_id}"
    all_dates = []
    for page in range(1, max_pages + 1):
        p = dict(params)
        p["skip"] = (page - 1) * 100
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
        await asyncio.sleep(DELAY)
    if all_dates:
        return f"max={max(all_dates)} min={min(all_dates)} total={len(all_dates)}"
    return "no dates"


async def main():
    today = date.today()
    to_date = (today - timedelta(days=8)).isoformat()
    from_date = "2026-01-01"
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for ind in ["0", "1"]:
            print(f"report6 ind={ind}: {await probe(session, 6, {'indicatorID': ind, 'fromDate': from_date, 'toDate': to_date})}")


if __name__ == "__main__":
    asyncio.run(main())