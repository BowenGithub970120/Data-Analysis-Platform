"""用 indicatorID 探测 MLA report5/6 上游最新日期。"""
import asyncio
import aiohttp
from datetime import date, timedelta

BASE = "https://api-mlastatistics.mla.com.au"
DELAY = 1.5


async def probe(session, rpt_id, params):
    url = f"{BASE}/report/{rpt_id}"
    try:
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=60)) as resp:
            if resp.status != 200:
                return f"HTTP {resp.status}"
            data = await resp.json()
            rows = data.get("data", [])
            if not rows:
                return "empty"
            for df in ["calendar_date", "report_date", "result_date", "indicator_date"]:
                if df in rows[0]:
                    dates = [r.get(df, "") for r in rows if r.get(df)]
                    return f"max={max(dates)} rows={len(rows)}"
            return f"rows={len(rows)} keys={list(rows[0].keys())[:6]}"
    except Exception as e:
        return f"EXC {type(e).__name__}: {str(e)[:80]}"


async def main():
    today = date.today()
    to_date = (today - timedelta(days=8)).isoformat()
    from_date = "2026-01-01"
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for rpt_id, params in [
            (5, {"indicatorID": "0", "fromDate": from_date, "toDate": to_date}),
            (5, {"indicatorID": "1", "fromDate": from_date, "toDate": to_date}),
            (6, {"indicatorID": "0", "fromDate": from_date, "toDate": to_date}),
            (6, {"indicatorID": "1", "fromDate": from_date, "toDate": to_date}),
        ]:
            print(f"report{rpt_id} {params}: {await probe(session, rpt_id, params)}")
            await asyncio.sleep(DELAY)


if __name__ == "__main__":
    asyncio.run(main())