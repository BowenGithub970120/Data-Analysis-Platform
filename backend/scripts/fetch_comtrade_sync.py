"""
同步版 UN Comtrade 数据拉取，使用 requests + 重试。
年份: 2020-2024
"""

import sqlite3
import time
from pathlib import Path

import requests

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
SESSION = requests.Session()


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
            print(f"  UPSERT ERROR: {e}")
    conn.commit()
    return n


def fetch_with_retry(url, max_retries=3):
    for attempt in range(max_retries):
        try:
            resp = SESSION.get(url, timeout=20)
            if resp.status_code == 429:
                wait = 10 * (attempt + 1)
                print(f"    429, waiting {wait}s...")
                time.sleep(wait)
                continue
            if resp.status_code == 200:
                return resp.json().get("data", [])
            print(f"    HTTP {resp.status_code}")
            return []
        except Exception as e:
            print(f"    ERROR (attempt {attempt + 1}): {e}")
            time.sleep(5)
    return []


def main():
    conn = sqlite3.connect(str(DB_PATH))
    total = len(YEARS) * len(REPORTERS) * len(HS_CODES) * len(FLOWS)
    print(f"开始: {len(YEARS)}年 × {len(REPORTERS)}国 × {len(HS_CODES)}HS × {len(FLOWS)}流向 = {total} 请求")
    print("=" * 60)

    total_requests = 0
    total_rows = 0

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

                    records = fetch_with_retry(url)
                    if records:
                        n = upsert_rows(conn, records)
                        year_rows += n
                        total_rows += n
                        print(f"  [{total_requests:4d}/{total}] {label}: {len(records)} API → {n} DB", flush=True)
                    else:
                        print(f"  [{total_requests:4d}/{total}] {label}: 0 rows", flush=True)

                    time.sleep(1.5)

        print(f"--- {year} 年完成: {year_rows} 行入库 ---", flush=True)

    print("=" * 60)
    print(f"总计: {total_rows} 行入库", flush=True)

    cur = conn.execute("SELECT year, COUNT(*) FROM comtrade_trade_by_partner GROUP BY year ORDER BY year")
    print("\n最终数据:")
    for y, c in cur:
        print(f"  {y}: {c} 行")
    conn.close()
    SESSION.close()


if __name__ == "__main__":
    main()
