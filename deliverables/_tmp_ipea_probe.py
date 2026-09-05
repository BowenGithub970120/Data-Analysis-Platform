"""检测 ipeadata.gov.br 可达性 + Brazil IPEA 表当前日期。"""
import asyncio
import aiohttp
import sqlite3

URLS = {
    "ipeadata_api": "http://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERIE('ABATE12_ABPEBO12'))",
    "ipeadata_api_https": "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERIE('ABATE12_ABPEBO12'))",
    "ipeadata_home": "https://www.ipeadata.gov.br/",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=30)
    for proxy in [None, "http://127.0.0.1:17891"]:
        print(f"----- proxy={proxy} -----")
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for name, url in URLS.items():
                try:
                    async with session.get(url, proxy=proxy) as resp:
                        body = await resp.read()
                        print(f"[{name}] HTTP {resp.status} bytes={len(body)} head={body[:120]!r}")
                except Exception as e:
                    print(f"[{name}] EXC {type(e).__name__}: {str(e)[:120]}")
                await asyncio.sleep(0.5)


async def check_db():
    db = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db"
    conn = sqlite3.connect(db)
    for t in ["ipea_abate12_abpebo12", "ipea_ifs12_beefb12", "ipea_deral12_prbgo12"]:
        try:
            rows = conn.execute(f'SELECT MAX(period), COUNT(*) FROM "{t}"').fetchone()
            print(f"[db] {t}: max_period={rows[0]} rows={rows[1]}")
        except Exception as e:
            print(f"[db] {t}: ERR {e}")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
    asyncio.run(check_db())