"""
裸 HTTP 拉取 UN Comtrade by partner 数据，不依赖 http_client/fetch_state。
"""

import asyncio
import sqlite3
from pathlib import Path

import aiohttp

backend_root = Path(__file__).resolve().parent.parent
DB_PATH = backend_root.parent / "data" / "cattle_global" / "cattle_comtrade.db"

REPORTERS = [
    ("中国", 156),
    ("美国", 840),
    ("巴西", 76),
    ("阿根廷", 32),
    ("澳大利亚", 36),
    ("乌拉圭", 858),
    ("新西兰", 554),
    ("加拿大", 124),
]
HS_CODES = ["0201", "0202", "020610", "020621", "020622", "020629", "020230"]
FLOWS = [("M", "进口"), ("X", "出口")]
YEARS = list(range(2020, 2025))


def upsert_rows(conn, rows):
    if not rows:
        return 0
    n = 0
    for r in rows:
        try:
            conn.execute(
                """INSERT OR REPLACE INTO comtrade_trade_by_partner
                   (reporter_code, reporter_name, reporter_iso,
                    partner_code, partner_name_en, partner_name_cn, partner_iso,
                    cmd_code, cmd_desc, flow_code, flow_desc,
                    year, period, value_usd, net_weight_kg, gross_weight_kg,
                    qty, qty_unit_code, qty_unit_desc,
                    created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, datetime('now'))""",
                (
                    r.get("reporterCode"),
                    r.get("reporterDesc"),
                    r.get("reporterISO"),
                    r.get("partnerCode"),
                    r.get("partnerDesc"),
                    None,
                    r.get("partnerISO"),
                    r.get("cmdCode"),
                    r.get("cmdDesc"),
                    r.get("flowCode"),
                    r.get("flowDesc"),
                    r.get("refYear"),
                    r.get("period"),
                    r.get("primaryValue"),
                    r.get("netWgt"),
                    r.get("grossWgt"),
                    r.get("qty"),
                    r.get("qtyUnitCode"),
                    r.get("qtyUnitDesc"),
                ),
            )
            n += 1
        except Exception as e:
            print(f"  UPSERT ERROR: {e} | keys={list(r.keys())[:5]}")
    conn.commit()
    return n


async def main():
    conn = sqlite3.connect(str(DB_PATH))
    session = aiohttp.ClientSession()
    total_requests = 0
    total_rows = 0
    empty_count = 0
    error_count = 0

    total = len(YEARS) * len(REPORTERS) * len(HS_CODES) * len(FLOWS)
    print(f"开始: {len(YEARS)}年 × {len(REPORTERS)}国 × {len(HS_CODES)}HS × {len(FLOWS)}流向 = {total} 请求")
    print("=" * 60)

    for year in YEARS:
        year_rows = 0
        for reporter_name, reporter_code in REPORTERS:
            for cmd_code in HS_CODES:
                for flow_code, flow_name in FLOWS:
                    total_requests += 1
                    label = f"{year} {reporter_name} HS{cmd_code} {flow_name}"

                    url = (
                        f"https://comtradeapi.un.org/public/v1/preview/C/A/HS"
                        f"?reporterCode={reporter_code}"
                        f"&period={year}"
                        f"&cmdCode={cmd_code}"
                        f"&flowCode={flow_code}"
                    )

                    try:
                        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                            if resp.status == 429:
                                print(f"  [{total_requests:4d}] {label}: 429 RATE LIMITED, waiting 10s...")
                                error_count += 1
                                await asyncio.sleep(10)
                                continue
                            if resp.status != 200:
                                print(f"  [{total_requests:4d}] {label}: HTTP {resp.status}")
                                error_count += 1
                                await asyncio.sleep(3)
                                continue

                            data = await resp.json()
                            records = data.get("data", [])
                            if records:
                                n = upsert_rows(conn, records)
                                year_rows += n
                                total_rows += n
                                print(f"  [{total_requests:4d}] {label}: {len(records)} API → {n} DB")
                            else:
                                empty_count += 1
                                print(f"  [{total_requests:4d}] {label}: 0 rows (API returned empty)")

                    except Exception as e:
                        error_count += 1
                        print(f"  [{total_requests:4d}] {label}: ERROR: {e}")

                    # 间隔 2 秒
                    await asyncio.sleep(2)

        print(f"--- {year} 年完成: {year_rows} 行入库 ---")

    await session.close()

    print("=" * 60)
    print(f"总计: {total_requests} 请求, {total_rows} 行入库, {empty_count} 空, {error_count} 错误")

    # 最终统计
    cur = conn.execute("SELECT year, COUNT(*) FROM comtrade_trade_by_partner GROUP BY year ORDER BY year")
    print("\n最终数据:")
    for y, c in cur:
        print(f"  {y}: {c} 行")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
