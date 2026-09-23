"""巴西SECEX数据采集脚本。

用法:
  python scripts/run_secex_fetch.py                 # 全量采集（断点续采）
  python scripts/run_secex_fetch.py --year 2021      # 采集单年
  python scripts/run_secex_fetch.py --test           # 测试模式：1个slice
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


async def run_fetch(start_year: int = 2018, end_year: int | None = None, test_mode: bool = False):
    import time

    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import fetch_brazil_secex
    from backend.src.shared.core.config import settings

    db_path = str(settings.DB_PATH_BRAZIL)
    print(f"DB: {db_path}")
    print(f"年份: {start_year}-{end_year or '当前'}")

    if test_mode:
        print("测试模式: 只拉取 1 个 slice (2025-01 export 02013000)")
        result = await _test_single(db_path, "02013000", 2025, 1, "export")
        print(f"结果: {result}")
        return

    t0 = time.time()
    print("\n开始采集...")
    result = await fetch_brazil_secex(db_path, start_year=start_year, end_year=end_year)
    elapsed = time.time() - t0

    print("\n=== 采集完成 ===")
    print(f"  新插入: {result['inserted']:,d}")
    print(f"  跳过:   {result['skipped']:,d}")
    print(f"  错误:   {result['errors']}")
    print(f"  耗时:   {elapsed / 60:.1f} 分钟")


async def _test_single(db_path: str, ncm: str, year: int, month: int, flow: str) -> dict:
    import sqlite3

    import pandas as pd

    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import (
        _METRICS_EXPORT,
        _METRICS_IMPORT,
        _RENAME_MAP,
        BASE_URL,
        _upsert_row,
    )
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient

    client = HttpClient(delay=10.0, max_retries=5, timeout=60)
    period_str = f"{year}-{month:02d}"
    metrics = _METRICS_EXPORT if flow == "export" else _METRICS_IMPORT

    try:
        payload = await client.post_json(
            f"{BASE_URL}/general",
            json_body={
                "flow": flow,
                "monthDetail": True,
                "period": {"from": period_str, "to": period_str},
                "filters": [{"filter": "ncm", "values": [ncm]}],
                "details": ["ncm", "country", "state", "via", "urf"],
                "metrics": metrics,
            },
        )
        await client.close()

        rows = payload.get("data", {}).get("list", [])
        if not rows:
            return {"rows": 0, "msg": "空列表"}

        df = pd.DataFrame(rows)
        df = df.rename(columns={k: v for k, v in _RENAME_MAP.items() if k in df.columns})
        df["period"] = df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2)
        if "ncm" in df.columns:
            df["hs6"] = df["ncm"].str[:6]
        df["flow_es"] = flow
        df["flow_zh"] = "出口" if flow == "export" else "进口"

        conn = sqlite3.connect(db_path)
        n = 0
        for _, row in df.iterrows():
            record = {
                "ncm": row.get("ncm"),
                "hs6": row.get("hs6"),
                "state_es": row.get("state_es"),
                "transport_es": row.get("transport_es"),
                "customs_office_es": row.get("customs_office_es"),
                "country_es": row.get("country_es"),
                "flow_es": row.get("flow_es"),
                "flow_zh": row.get("flow_zh"),
                "year": int(row.get("year", 0)),
                "month": int(row.get("month", 0)),
                "period": row.get("period"),
                "value_usd": row.get("value_usd"),
                "weight_kg": row.get("weight_kg"),
                "qty_stat": row.get("qty_stat"),
                "freight_usd": row.get("freight_usd"),
                "insurance_usd": row.get("insurance_usd"),
            }
            _upsert_row(conn, "secex_trade", record)
            n += 1
        conn.commit()
        conn.close()

        return {"rows": n, "columns": list(df.columns)[:10], "sample_ncm": df["ncm"].iloc[0]}
    except Exception as e:
        await client.close()
        return {"rows": 0, "error": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="巴西SECEX数据采集")
    parser.add_argument("--year", type=int, help="采集单年")
    parser.add_argument("--start", type=int, default=2018, help="起始年 (默认2018)")
    parser.add_argument("--end", type=int, help="结束年 (默认当前)")
    parser.add_argument("--test", action="store_true", help="测试模式")
    args = parser.parse_args()

    start = args.year or args.start
    end = args.year or args.end

    asyncio.run(run_fetch(start_year=start, end_year=end, test_mode=args.test))
