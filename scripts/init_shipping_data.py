"""一次性初始化航运运价数据 — 依次运行 5 个采集器。

直接调用 adapter 层（绕过 Collector/handler 的 fetch() 方法问题），
将历史数据写入 shipping_freight.db。

用法: python scripts/init_shipping_data.py [--source cicfi|scfi|ccfi|bdi|bdti|all]
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from pathlib import Path

# 确保 backend 在 sys.path 中
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("init_shipping")

from backend.src.shared.core.config import settings  # noqa: E402

SOURCES = ["cicfi", "scfi", "ccfi", "bdi", "bdti"]


async def run_adapter(source: str, db_path: str) -> dict[str, int]:
    """动态加载并运行指定数据源的 adapter。"""
    match source:
        case "cicfi":
            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter import (
                fetch_cicfi,
            )

            return await fetch_cicfi(db_path)
        case "scfi":
            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.scfi_adapter import fetch_scfi

            return await fetch_scfi(db_path)
        case "ccfi":
            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.ccfi_adapter import fetch_ccfi

            return await fetch_ccfi(db_path)
        case "bdi":
            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter import fetch_bdi

            return await fetch_bdi(db_path)
        case "bdti":
            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter import fetch_bdti

            return await fetch_bdti(db_path)
        case _:
            raise ValueError(f"未知数据源: {source}")


async def main(targets: list[str]) -> None:
    db_path = str(settings.DB_PATH_SHIPPING_FREIGHT)
    logger.info("数据库路径: %s", db_path)
    logger.info("目标数据源: %s", ", ".join(targets))
    logger.info("=" * 60)

    summary: dict[str, dict[str, int]] = {}
    total_start = time.monotonic()

    for i, source in enumerate(targets, 1):
        logger.info("[%d/%d] 开始采集 %s ...", i, len(targets), source.upper())
        src_start = time.monotonic()

        try:
            result = await run_adapter(source, db_path)
            elapsed = time.monotonic() - src_start
            summary[source] = result
            logger.info(
                "[%d/%d] %s 完成 (%.1fs): 新增=%d, 跳过=%d, 错误=%d",
                i,
                len(targets),
                source.upper(),
                elapsed,
                result.get("inserted", 0),
                result.get("skipped", 0),
                result.get("errors", 0),
            )
        except Exception as exc:
            elapsed = time.monotonic() - src_start
            logger.error("[%d/%d] %s 失败 (%.1fs): %s", i, len(targets), source.upper(), elapsed, exc)
            summary[source] = {"inserted": 0, "skipped": 0, "errors": 1, "exception": str(exc)}

    total_elapsed = time.monotonic() - total_start
    logger.info("=" * 60)
    logger.info("全部完成! 总耗时: %.1fs", total_elapsed)
    logger.info("汇总:")
    total_inserted = 0
    total_skipped = 0
    total_errors = 0
    for source, result in summary.items():
        ins = result.get("inserted", 0)
        skp = result.get("skipped", 0)
        err = result.get("errors", 0)
        total_inserted += ins
        total_skipped += skp
        total_errors += err
        status = "✅" if err == 0 else "❌"
        logger.info("  %s %-6s: 新增=%d, 跳过=%d, 错误=%d", status, source.upper(), ins, skp, err)
    logger.info("  ─────────────────────────────")
    logger.info("  合计: 新增=%d, 跳过=%d, 错误=%d", total_inserted, total_skipped, total_errors)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="一次性初始化航运运价数据")
    parser.add_argument(
        "--source",
        "-s",
        choices=["all"] + SOURCES,
        default="all",
        help="指定数据源 (默认 all)",
    )
    args = parser.parse_args()

    targets = SOURCES if args.source == "all" else [args.source]
    asyncio.run(main(targets))
