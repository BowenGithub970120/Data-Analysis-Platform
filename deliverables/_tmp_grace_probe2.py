import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"
BASE = "https://neptune.gsfc.nasa.gov/sites/default/files/geo/gsfc.glb_.200204_{ym}_rl06v2.0_obp-ice6gd_halfdegree.nc"


async def probe(session, url):
    try:
        async with session.head(url, timeout=aiohttp.ClientTimeout(total=30), allow_redirects=True) as resp:
            print(f"HEAD {url.split('/')[-1]} -> {resp.status} len={resp.headers.get('Content-Length')}")
    except Exception as e:
        print(f"HEAD {url.split('/')[-1]} -> ERR {type(e).__name__}")


async def main():
    async with aiohttp.ClientSession() as session:
        for ym in ["202604", "202605", "202606", "202607", "202608", "202609"]:
            await probe(session, BASE.format(ym=ym))


asyncio.run(main())
