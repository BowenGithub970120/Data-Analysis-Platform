"""探测 MLA API 各 report 上游最新日期，判断 MLA 源级白名单是否可摘除。"""
import asyncio
import aiohttp
from datetime import date, timedelta

BASE = "https://api-mlastatistics.mla.com.au"
DELAY = 1.5


async def probe_report(session, rpt_id, from_date, to_date, extra=None):
    url = f"{BASE}/report/{rpt_id}"
    params = {"fromDate": from_date, "toDate": to_date}
    if extra:
        params.update(extra)
    try:
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=60)) as resp:
            if resp.status != 200:
                return f"HTTP {resp.status}"
            data = await resp.json()
            rows = data.get("data", [])
            if not rows:
                return "empty"
            # 找日期字段
            date_fields = ["calendar_date", "report_date", "result_date", "indicator_date"]
            for df in date_fields:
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
        # report3 (slaughter_prod), report5 (indicators), report6 (saleyard)
        for rpt_id in [3, 5, 6]:
            extra = None
            if rpt_id == 5:
                extra = {"indicator": "0"}
            if rpt_id == 6:
                extra = {"species": "1", "saleyard": "1", "indicator": "1"}
            print(f"report{rpt_id}: {await probe_report(session, rpt_id, from_date, to_date, extra)}")
            await asyncio.sleep(DELAY)


if __name__ == "__main__":
    asyncio.run(main())