"""Agridata 数据初始化脚本 —— 按年分批拉取全量历史数据。

策略：每年一次请求（避免单次请求 16 年全量超时），写入 cattle_europe.db。
"""

import asyncio
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.agridata_adapter import AgridataAdapter
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient

YEARS = list(range(2010, 2027))  # 2010-2026


async def fetch_year(adapter: AgridataAdapter, db_path: str, year: int, endpoint: str, table: str) -> dict:
    """拉取单年数据，直接调用底层方法。"""
    import aiohttp

    url = f"https://api.tech.ec.europa.eu/agrifood{endpoint}"
    params = {
        "beginDate": f"01/01/{year}",
        "endDate": f"31/12/{year}",
        "page": 0,
    }

    total = 0
    page = 0
    start = time.time()

    async with aiohttp.ClientSession() as session:
        while True:
            params["page"] = page
            try:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=120)) as resp:
                    if resp.status == 429:
                        print(f"  [{year}] page={page} 429, waiting 60s...")
                        await asyncio.sleep(60)
                        continue
                    if resp.status != 200:
                        text = await resp.text()
                        print(f"  [{year}] page={page} HTTP {resp.status}: {text[:200]}")
                        break
                    data = await resp.json()
            except Exception as e:
                print(f"  [{year}] page={page} error: {e}")
                break

            if not isinstance(data, list) or not data:
                break

            # 清洗 + 写入（复用 adapter 的清洗逻辑）
            clean_rows = []
            for row in data:
                cleaned = adapter._clean_row(row, table)
                if cleaned is not None:
                    clean_rows.append(cleaned)

            if clean_rows:
                # 直接写 DB
                import sqlite3

                conn = sqlite3.connect(db_path)
                try:
                    adapter._ensure_table(conn, table)
                    n = adapter._upsert_rows(conn, table, clean_rows)
                    total += n
                finally:
                    conn.close()

            print(f"  [{year}] page={page}: {len(clean_rows)} cleaned, {total} total ({(time.time() - start):.1f}s)")

            # 检查是否有下一页
            if len(data) < 1000:  # API 默认 page size 足够大，少于此数表示最后一页
                break

            page += 1
            await asyncio.sleep(2)

    return {"year": year, "total": total, "time": time.time() - start}


async def main():
    client = HttpClient(delay=1.0, max_retries=1, timeout=120)
    adapter = AgridataAdapter(client)
    db_path = str(PROJECT_ROOT / "data" / "cattle_global" / "cattle_europe.db")

    # 清空表
    import sqlite3

    conn = sqlite3.connect(db_path)
    for tbl in ["agridata_beef_prices", "agridata_cereal_prices"]:
        adapter._ensure_table(conn, tbl)
        conn.execute(f'DELETE FROM "{tbl}"')
        conn.commit()
        print(f"Cleared {tbl}")
    conn.close()

    total_beef = 0
    total_cereal = 0

    for year in YEARS:
        print(f"\n=== Beef {year} ===")
        result = await fetch_year(adapter, db_path, year, "/api/beef/prices", "agridata_beef_prices")
        total_beef += result["total"]

    for year in YEARS:
        print(f"\n=== Cereal {year} ===")
        result = await fetch_year(adapter, db_path, year, "/api/cereal/prices", "agridata_cereal_prices")
        total_cereal += result["total"]

    await client.close()

    print("\n=== DONE ===")
    print(f"Beef: {total_beef} rows")
    print(f"Cereal: {total_cereal} rows")


if __name__ == "__main__":
    asyncio.run(main())
