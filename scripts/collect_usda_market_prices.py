#!/usr/bin/env python
"""USDA 市场价格数据采集 CLI。

用法:
    python scripts/collect_usda_market_prices.py --start-year 2010 --end-year 2024
    python scripts/collect_usda_market_prices.py --report-types "Slaughter Steers,Choice Cutout"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.apps.crawler.cattle_global.services.usda_price_collector import (
    USDAPriceCollector,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="采集 USDA 市场价格数据")
    parser.add_argument(
        "--start-year",
        type=int,
        default=2010,
        help="起始年份（默认 2010）",
    )
    parser.add_argument(
        "--end-year",
        type=int,
        default=2024,
        help="结束年份（默认 2024）",
    )
    parser.add_argument(
        "--report-types",
        type=str,
        default=None,
        help="报告类型（逗号分隔），默认全部 10 个",
    )
    args = parser.parse_args()

    report_types: list[str] | None = None
    if args.report_types:
        report_types = [t.strip() for t in args.report_types.split(",") if t.strip()]

    collector = USDAPriceCollector()
    results = collector.collect(args.start_year, args.end_year, report_types)

    total = sum(results.values())
    print(f"\n采集完成: {total} 条记录")
    for rtype, count in results.items():
        print(f"  {rtype}: {count} 条")


if __name__ == "__main__":
    main()
