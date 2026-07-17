"""
直接逐请求拉取 UN Comtrade by partner 数据，不依赖 fetch_state。
年份: 2020-2024
报告国: 中国(156), 美国(840), 巴西(76), 阿根廷(32), 澳大利亚(36),
        乌拉圭(858), 新西兰(554), 加拿大(124)
HS编码: 0201(鲜冷), 0202(冻), 020610(鲜冷杂碎), 020621(冻舌),
        020622(冻肝), 020629(其他冻杂碎), 020230(冻去骨)
流向: M(进口), X(出口)
"""

import asyncio
import sqlite3
import sys
from pathlib import Path

# 添加 backend 到 sys.path
backend_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_root))

from src.apps.crawler.cattle_global.infrastructure.adapters.http_client import http_client

DB_PATH = backend_root.parent / "data" / "cattle_global" / "cattle_comtrade.db"

REPORTERS = {
    "中国": 156,
    "美国": 840,
    "巴西": 76,
    "阿根廷": 32,
    "澳大利亚": 36,
    "乌拉圭": 858,
    "新西兰": 554,
    "加拿大": 124,
}

HS_CODES = ["0201", "0202", "020610", "020621", "020622", "020629", "020230"]
FLOWS = {"M": "进口", "X": "出口"}
YEARS = list(range(2020, 2025))  # 2020-2024

# 总共 5年 × 8国 × 7HS × 2流向 = 560 个请求


def upsert_rows(conn: sqlite3.Connection, rows: list[dict]) -> int:
    """批量 upsert，返回实际插入/更新的行数"""
    if not rows:
        return 0
    inserted = 0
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
            inserted += 1
        except Exception as e:
            print(f"  UPSERT ERROR: {e}")
    conn.commit()
    return inserted


async def fetch_one(year: int, reporter_code: int, reporter_name: str, cmd_code: str, flow_code: str) -> list[dict]:
    """拉取单次请求的数据"""
    url = (
        f"https://comtradeapi.un.org/public/v1/preview/C/A/HS"
        f"?reporterCode={reporter_code}"
        f"&period={year}"
        f"&cmdCode={cmd_code}"
        f"&flowCode={flow_code}"
    )
    try:
        data = await http_client.get(url)
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return []
    except Exception as e:
        print(f"    API ERROR: {e}")
        return []


async def main():
    conn = sqlite3.connect(str(DB_PATH))
    total_requests = 0
    total_rows = 0
    failed = 0

    print(
        f"开始拉取 {len(YEARS)} 年 × {len(REPORTERS)} 国 × {len(HS_CODES)} HS × {len(FLOWS)} 流向 = {len(YEARS) * len(REPORTERS) * len(HS_CODES) * len(FLOWS)} 个请求"
    )
    print("=" * 60)

    for year in YEARS:
        year_rows = 0
        for reporter_name, reporter_code in REPORTERS.items():
            for cmd_code in HS_CODES:
                for flow_code, flow_name in FLOWS.items():
                    total_requests += 1
                    label = f"{year} {reporter_name}({reporter_code}) HS{cmd_code} {flow_name}"
                    rows = await fetch_one(year, reporter_code, reporter_name, cmd_code, flow_code)

                    if rows:
                        n = upsert_rows(conn, rows)
                        year_rows += n
                        print(f"  [{total_requests:4d}] {label}: {len(rows)} API → {n} DB")
                    else:
                        failed += 1
                        print(f"  [{total_requests:4d}] {label}: EMPTY")

                    # 间隔 2.5 秒避免 429
                    await asyncio.sleep(2.5)

        print(f"--- {year} 年完成: {year_rows} 行入库 ---")

    print("=" * 60)
    print(f"总计: {total_requests} 请求, {total_rows} 行入库, {failed} 空响应")

    # 最终统计
    cur = conn.execute("SELECT year, COUNT(*) FROM comtrade_trade_by_partner GROUP BY year ORDER BY year")
    print("\n最终数据:")
    for y, c in cur:
        print(f"  {y}: {c} 行")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
