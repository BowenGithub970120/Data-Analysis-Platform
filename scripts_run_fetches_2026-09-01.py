"""一次性采集刷新脚本（2026-09-01 修复 CRIT 7）。

清掉环境死代理（127.0.0.1:17891），使 httpx(UK)/faostat 直连上游；
aiohttp(ABS/Climate) 默认不读代理，本就直连。
"""

import asyncio
import os
import sys

ROOT = r"C:\Users\Scarcity\Desktop\Data-analysis"
sys.path.insert(0, ROOT)

# ── 关键：清掉死代理，避免 httpx(UK) / faostat 走代理失败 ──
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "PROXY_HTTP", "PROXY_HTTPS"):
    os.environ.pop(k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

BASE = os.path.join(ROOT, "data", "cattle_global")


async def main() -> None:
    # 1) Australia ABS + ITPI_EXP (aiohttp)
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_abs import fetch_australia_abs

    r = await fetch_australia_abs(os.path.join(BASE, "cattle_australia.db"))
    print("AUSTRALIA:", r, flush=True)

    # 2) Climate / pasture soil moisture (aiohttp)
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import fetch_climate

    r2 = await fetch_climate(os.path.join(BASE, "cattle_climate.db"))
    print("CLIMATE:", r2, flush=True)

    # 3) UK DEFRA/AHDB (httpx, 直连绕过死代理)
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uk_defra import fetch_uk_data

    r3 = await fetch_uk_data(os.path.join(BASE, "cattle_uk.db"))
    print("UK:", r3, flush=True)

    # 4) FAOSTAT Trade (aiohttp, 273MB zip)
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import run_faostat_trade_sync

    r4 = run_faostat_trade_sync(os.path.join(BASE, "cattle_fao.db"))
    print("FAOSTAT:", r4, flush=True)


if __name__ == "__main__":
    asyncio.run(main())
    print("ALL DONE", flush=True)
