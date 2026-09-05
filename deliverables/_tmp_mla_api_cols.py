"""探针：调用 MLA API 各 report，打印返回列名与样本，用于构建 v2→v1 列映射。"""
import asyncio
import json
import sys

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")
import aiohttp  # noqa: E402

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import (  # noqa: E402
    REPORTS_V2,
    BASE_URL,
)

# 每个 report 的简单参数（仅取一页看列结构）
SIMPLE_PARAMS = {
    1: {"fromDate": "2026-01-01", "toDate": "2026-08-29"},
    2: {"year": 2025, "stateID": "NSW"},
    3: {"fromDate": "2026-01-01", "toDate": "2026-08-29"},
    4: {"category": "Cattle", "fromDate": "2026-01-01", "toDate": "2026-08-29"},
    5: {"indicatorID": 0, "fromDate": "2026-01-01", "toDate": "2026-08-29"},
    6: {"indicatorID": 0, "fromDate": "2026-01-01", "toDate": "2026-08-29"},
    7: {"countryID": "AUS", "fromDate": "2026-01-01", "toDate": "2026-08-29"},
    8: {"fromDate": "2026-01-01", "toDate": "2026-08-29"},
    9: {"fromDate": "2026-01-01", "toDate": "2026-08-29"},
    10: {"stateID": "NSW", "species": "Cattle", "fromDate": "2026-01-01", "toDate": "2026-08-29"},
}


async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        for rpt in REPORTS_V2:
            rid = rpt["id"]
            params = SIMPLE_PARAMS.get(rid)
            if not params:
                continue
            url = f"{BASE_URL}/report/{rid}"
            try:
                async with session.get(url, params={**params, "page": 1}) as resp:
                    if resp.status != 200:
                        print(f"--- report{rid}: HTTP {resp.status}")
                        continue
                    d = await resp.json()
                    data = d.get("data", [])
                    total = d.get("total number rows")
                    if not data:
                        print(f"--- report{rid}: total={total} rows=0")
                        continue
                    cols = list(data[0].keys())
                    print(f"--- report{rid} ({rpt['name']}): total={total} rows={len(data)}")
                    print(f"    cols: {cols}")
                    print(f"    sample: {json.dumps(data[0], ensure_ascii=False)[:300]}")
            except Exception as e:  # noqa: BLE001
                print(f"--- report{rid}: ERR {e}")
            await asyncio.sleep(1.5)


if __name__ == "__main__":
    asyncio.run(main())
