"""SECEX 缺失月份补采脚本。
清理假完成后，仅重跑 2019-2024 区间内缺失的切片。
已完成的切片会被 fetch_state 跳过（不触发 API）。

使用方式: 在项目根目录下运行
  python -m backend.src.apps.crawler.cattle_global.scripts.secex_backfill_missing
"""

import asyncio
import logging
from pathlib import Path

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import (
    fetch_brazil_secex,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("secex_backfill")

# 自动检测项目根目录（向上找包含 backend/ 的目录）
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
DB_PATH = str(_PROJECT_ROOT / "data" / "cattle_global" / "cattle_brazil.db")


async def main():
    logger.info("启动 SECEX 缺失月份补采 (2019-2024)...")
    result = await fetch_brazil_secex(DB_PATH, start_year=2019, end_year=2024)
    logger.info("补采完成: %s", result)


if __name__ == "__main__":
    asyncio.run(main())
