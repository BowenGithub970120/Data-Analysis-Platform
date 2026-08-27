"""抓取 2026 年巴西 SECEX 数据 — 使用项目 Python 调用 adapter。"""

import asyncio
import logging
import os
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "backend" / "src"))
os.chdir(str(project_root))

# 开启 DEBUG 日志以便看到进度
logging.basicConfig(level=logging.DEBUG, format="%(asctime)s [%(levelname)s] %(message)s")

from apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import fetch_brazil_secex

DB_PATH = str(project_root / "data" / "cattle_global" / "cattle_brazil.db")


async def main():
    print(f"[2026 SECEX] DB: {DB_PATH}", flush=True)
    print("[2026 SECEX] delay=10s (adapter 已修改), 开始抓取 2026 年数据...", flush=True)

    result = await fetch_brazil_secex(
        source_db_path=DB_PATH,
        start_year=2026,
        end_year=2026,
    )
    print(
        f"[2026 SECEX] 完成: inserted={result['inserted']}, skipped={result['skipped']}, errors={result['errors']}",
        flush=True,
    )


if __name__ == "__main__":
    asyncio.run(main())
