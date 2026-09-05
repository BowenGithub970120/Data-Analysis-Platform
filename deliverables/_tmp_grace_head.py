"""HEAD 探测 GSFC GRACE 文件 + 检查是否有更新版本。"""
import asyncio
import aiohttp

URLS = {
    "gsfc_202603": "https://neptune.gsfc.nasa.gov/sites/default/files/geo/gsfc.glb_.200204_202603_rl06v2.0_obp-ice6gd_halfdegree.nc",
    "gsfc_202509": "https://neptune.gsfc.nasa.gov/sites/default/files/geo/gsfc.glb_.200204_202509_rl06v2.0_obp-ice6gd_halfdegree.nc",
    "gsfc_202606": "https://neptune.gsfc.nasa.gov/sites/default/files/geo/gsfc.glb_.200204_202606_rl06v2.0_obp-ice6gd_halfdegree.nc",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for name, url in URLS.items():
            try:
                async with session.head(url, proxy="http://127.0.0.1:17891", allow_redirects=True) as resp:
                    print(f"[{name}] HEAD {resp.status} len={resp.headers.get('Content-Length','?')} type={resp.headers.get('Content-Type','')}")
            except Exception as e:
                print(f"[{name}] EXC {type(e).__name__}: {str(e)[:140]}")
            await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())