"""探针：report10 正确参数 + v1 表 DDL 唯一约束检查。"""
import asyncio
import json
import sys

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")
import aiohttp  # noqa: E402
import sqlite3  # noqa: E402

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import BASE_URL  # noqa: E402

DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        for params in [
            {"stateID": "NSW", "species": "Cattle", "fromDate": "2026-01-01", "toDate": "2026-08-26"},
            {"stateID": "NSW", "species": "Sheep", "fromDate": "2026-01-01", "toDate": "2026-08-26"},
        ]:
            url = f"{BASE_URL}/report/10"
            try:
                async with session.get(url, params={**params, "page": 1}) as resp:
                    if resp.status != 200:
                        print(f"report10 {params}: HTTP {resp.status}")
                        continue
                    d = await resp.json()
                    data = d.get("data", [])
                    total = d.get("total number rows")
                    if not data:
                        print(f"report10 {params}: total={total} rows=0")
                        continue
                    print(f"report10 {params}: total={total} rows={len(data)}")
                    print(f"    cols: {list(data[0].keys())}")
                    print(f"    sample: {json.dumps(data[0], ensure_ascii=False)[:300]}")
            except Exception as e:  # noqa: BLE001
                print(f"report10 {params}: ERR {e}")
            await asyncio.sleep(1.5)

    print("\n=== v1 表 DDL（唯一约束检查）===")
    conn = sqlite3.connect(DB)
    for t in [
        "mla_report1_exports",
        "mla_report3_slaughter_prod",
        "mla_report4_yardings",
        "mla_report5_indicators_by_indicator",
        "mla_report6_indicators_by_saleyard",
        "mla_report7_global_cattle",
        "mla_report8_us_domestic",
        "mla_report9_us_import",
        "mla_report10_nlrs_slaughter",
    ]:
        row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
        sql = row[0] if row else "MISSING"
        has_unique = "UNIQUE" in sql.upper()
        print(f"{t}: UNIQUE={has_unique}")
        print(f"    {sql[:200]}")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
