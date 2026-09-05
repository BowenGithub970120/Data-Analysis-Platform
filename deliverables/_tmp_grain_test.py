"""运行 grain_futures 采集器验证限流恢复。"""
import asyncio
import logging

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from backend.src.apps.crawler.cattle_global.infrastructure.collectors.grain_futures_collector import (
    GrainFuturesCollector,
)


async def main() -> None:
    collector = GrainFuturesCollector()
    result = await collector.collect(full_refresh=False)
    print(f"\n[RESULT] success={result.success} inserted={result.rows_inserted} "
          f"skipped={result.rows_skipped} errors={result.rows_errors}")
    print(f"[RESULT] error_message={result.error_message}")


if __name__ == "__main__":
    asyncio.run(main())
