"""初始化 P0 气候数据源：GEE NDVI + GRACE + Pasture Weather 125。

用法: python scripts/init_p0_climate_data.py [--source gee_ndvi|grace|pasture_weather_125|all]

三个数据源独立运行，可单独指定。
"""

from __future__ import annotations

import asyncio
import sys
import os
import argparse

# 确保 backend 在 Python path 中
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend", "src"))


async def main(source: str) -> None:
    db_path = os.path.join(
        os.path.dirname(__file__), "..", "data", "cattle_global", "cattle_climate.db"
    )
    db_path = os.path.abspath(db_path)
    print(f"目标数据库: {db_path}")

    if source in ("gee_ndvi", "all"):
        print("\n" + "=" * 60)
        print("[1/3] 采集 GEE NDVI 植被指数（NASA POWER API，8牧区 × 5年）")
        print("=" * 60)
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.gee_ndvi_adapter import (
            fetch_gee_ndvi,
        )
        result = await fetch_gee_ndvi(db_path)
        print(f"  GEE NDVI 结果: inserted={result['inserted']}, errors={result['errors']}")

    if source in ("grace", "all"):
        print("\n" + "=" * 60)
        print("[2/3] 采集 GRACE 地下水储量异常")
        print("=" * 60)
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.grace_adapter import (
            fetch_grace_tws,
        )
        result = await fetch_grace_tws(db_path)
        print(f"  GRACE 结果: inserted={result['inserted']}, errors={result['errors']}")

    if source in ("pasture_weather_125", "all"):
        print("\n" + "=" * 60)
        print("[3/3] 采集牧场气象125点（Open-Meteo API，125点）")
        print("=" * 60)
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_weather_125_adapter import (
            fetch_pasture_weather_125,
        )
        result = await fetch_pasture_weather_125(db_path)
        print(f"  Pasture Weather 125 结果: inserted={result['inserted']}, errors={result['errors']}")

    print("\n" + "=" * 60)
    print("采集完成！")
    print("=" * 60)

    # 验证数据
    import sqlite3
    conn = sqlite3.connect(db_path)
    for table in ["gee_ndvi", "grace_tws", "pasture_weather_125"]:
        cur = conn.execute(f"SELECT COUNT(*) FROM {table}")
        cnt = cur.fetchone()[0]
        print(f"  {table}: {cnt} rows")
    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="初始化 P0 气候数据源")
    parser.add_argument(
        "--source",
        choices=["gee_ndvi", "grace", "pasture_weather_125", "all"],
        default="all",
        help="要采集的数据源（默认 all）",
    )
    args = parser.parse_args()
    asyncio.run(main(args.source))
