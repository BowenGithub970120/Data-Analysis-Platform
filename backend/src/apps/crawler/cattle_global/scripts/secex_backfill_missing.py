"""SECEX 缺失月份补采脚本。
清理假完成后，仅重跑 2019-2024 区间内缺失的切片。
已完成的切片会被 fetch_state 跳过（不触发 API）。
"""
import asyncio
import logging
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import (
    fetch_brazil_secex,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("secex_backfill")

DB_PATH = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db"


async def main():
    logger.info("启动 SECEX 缺失月份补采 (2019-2024)...")
    result = await fetch_brazil_secex(DB_PATH, start_year=2019, end_year=2024)
    logger.info("补采完成: %s", result)


if __name__ == "__main__":
    asyncio.run(main())
