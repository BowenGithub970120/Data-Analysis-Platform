"""实际运行 IPEA 适配器，验证可达性 + 刷新。"""
import asyncio
import sys
import io

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_ipea import fetch_brazil_ipea

DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db"


async def main():
    result = await fetch_brazil_ipea(DB, full_refresh=False)
    print(f"RESULT: {result}")


if __name__ == "__main__":
    asyncio.run(main())