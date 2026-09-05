"""查 report4 v2 表 max、indicator 列表、report5 各指标最新。"""
import asyncio
import sqlite3
import aiohttp

db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"
conn = sqlite3.connect(db)
print("== report4_saleyard_arrivals max ==")
r = conn.execute('SELECT MAX(result_date), COUNT(*) FROM report4_saleyard_arrivals').fetchone()
print("  v2 max_result_date=", r[0], "rows=", r[1])
# 检查是否有 result_date 空
null_count = conn.execute("SELECT COUNT(*) FROM report4_saleyard_arrivals WHERE result_date IS NULL OR result_date=''").fetchone()[0]
print("  v2 NULL result_date count:", null_count)

print("\n== mla_indicator 列表 ==")
inds = conn.execute("SELECT indicator_id, indicator_desc, indicator_units FROM mla_indicators").fetchall()
for i in inds:
    print("  ", i)
conn.close()


async def probe_report5():
    BASE = "https://api-mlastatistics.mla.com.au"
    timeout = aiohttp.ClientTimeout(total=40)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for ind_id in [i[0] for i in inds]:
            try:
                async with session.get(f"{BASE}/report/5", params={"indicatorID": str(ind_id), "fromDate": "2026-05-01", "toDate": "2026-08-26", "page": 1}) as resp:
                    if resp.status != 200:
                        print(f"  ind{ind_id}: HTTP {resp.status}")
                        continue
                    d = await resp.json()
                    data = d.get("data", [])
                    dates = sorted({str(x.get("calendar_date") or "") for x in data})
                    print(f"  ind{ind_id}: latest={dates[-2:] if dates else 'NONE'}")
            except Exception as e:
                print(f"  ind{ind_id}: ERR {e}")
            await asyncio.sleep(1.2)


asyncio.run(probe_report5())