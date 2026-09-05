"""重跑 MLA 采集，观察 v2 表写入与最新数据。"""
import asyncio
import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import (  # noqa: E402
    fetch_australia_mla,
)

SOURCE_DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"


async def main():
    result = await fetch_australia_mla(SOURCE_DB, full_refresh=False)
    print(f"\n[RESULT] mla: inserted={result['inserted']} errors={result['errors']}")


if __name__ == "__main__":
    asyncio.run(main())
