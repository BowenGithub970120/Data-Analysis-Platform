import asyncio
import shutil
import sqlite3
import sys
import os

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")

DB = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_uruguay.db"
BAK = r"C:\Users\Scarcity\Desktop\Data-analysis\data\backups\cattle_global\pre-verify\cattle_uruguay_pre_mercados_20260904.db"

os.makedirs(os.path.dirname(BAK), exist_ok=True)
shutil.copy2(DB, BAK)
print("backup:", BAK)

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import uruguay_adapter as U


async def main():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    import aiohttp

    async with aiohttp.ClientSession(headers={"User-Agent": U.UA}, trust_env=False) as session:
        candidate, count = await U._fetch_powerbi_expo_mercados(conn, session)
    print(f"\n>>> _fetch_powerbi_expo_mercados: candidate={candidate}, inserted={count}")

    print("\n=== 2026 各月 MAX(month) ===")
    for r in conn.execute(
        "SELECT year, MAX(month), COUNT(*) FROM inac_exportacion_mercados WHERE year=2026 GROUP BY year"
    ).fetchall():
        print(" ", r)

    print("\n=== 2026-06 dolares 8大市场（新数据） ===")
    for r in conn.execute(
        "SELECT mercado, value FROM inac_exportacion_mercados WHERE year=2026 AND month=6 AND valor='dolares' ORDER BY mercado"
    ).fetchall():
        print(" ", r)

    print("\n=== 2026-07 dolares 8大市场（新数据） ===")
    for r in conn.execute(
        "SELECT mercado, value FROM inac_exportacion_mercados WHERE year=2026 AND month=7 AND valor='dolares' ORDER BY mercado"
    ).fetchall():
        print(" ", r)

    conn.close()


asyncio.run(main())