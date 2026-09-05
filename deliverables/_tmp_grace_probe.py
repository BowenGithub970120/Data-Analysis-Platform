"""探测 GSFC GRACE mascon 最新数据文件可达性。"""
import asyncio
import aiohttp

URLS = {
    "gsfc_halfdegree_202603": "https://neptune.gsfc.nasa.gov/sites/default/files/geo/gsfc.glb_.200204_202603_rl06v2.0_obp-ice6gd_halfdegree.nc",
    "gsfc_home": "https://neptune.gsfc.nasa.gov/",
    "gsfc_grace_dir": "https://neptune.gsfc.nasa.gov/sites/default/files/geo/",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=40)
    for proxy in [None, "http://127.0.0.1:17891"]:
        print(f"----- proxy={proxy} -----")
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for name, url in URLS.items():
                try:
                    async with session.get(url, proxy=proxy, allow_redirects=True) as resp:
                        body = await resp.read()
                        print(f"[{name}] HTTP {resp.status} bytes={len(body)} type={resp.headers.get('Content-Type','')}")
                        if resp.status == 200:
                            print(f"    head={body[:80]!r}")
                except Exception as e:
                    print(f"[{name}] EXC {type(e).__name__}: {str(e)[:140]}")
                await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())