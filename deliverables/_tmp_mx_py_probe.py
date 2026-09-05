"""探测 Mexico SIAP / Paraguay SENACSA 官方源可达性与数据文件可解析性。"""
import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"  # 先直连；若失败再试代理

URLS = {
    "mexico_siap_cierre": "https://www.gob.mx/siap/articulos/cierre-pecuario",
    "mexico_siap_bovinos": "https://www.gob.mx/siap/articulos/produccion-pecuaria-bovinos",
    "mexico_siap_nube": "https://www.gob.mx/siap",
    "paraguay_senacsa_est": "https://www.senacsa.gov.py/estadisticas",
    "paraguay_senacsa_sitio": "https://www.senacsa.gov.py/sitio/index/estadisticas",
    "paraguay_senacsa_home": "https://www.senacsa.gov.py/",
}


async def probe(session, name, url):
    try:
        async with session.get(url, proxy=PROXY, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            body = await resp.read()
            ctype = resp.headers.get("Content-Type", "")
            print(f"[{name}] HTTP {resp.status} type={ctype} bytes={len(body)}")
            if resp.status == 200:
                head = body[:200].decode("utf-8", errors="ignore").replace("\n", " ")
                print(f"    head: {head[:180]}")
            return resp.status
    except Exception as e:
        print(f"[{name}] EXC {type(e).__name__}: {e}")
        return None


async def main():
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for name, url in URLS.items():
            await probe(session, name, url)
            await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())
