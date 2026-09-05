import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"

SHEETS = {
    "2026_finalidad": "12iiYC9MI7fBpqKCMJPuUSzEcny9IUxS0",
    "2026_mataderos": "1u6oh7rC9CyrKRrYF3tE1lmtDN6e_sFg4",
    "2025_cantidad_gral": "1DLJaEmkDpShtCo8y9otYxaOAgSRkT_39",
    "2025_finalidad": "10YYfl38oSlFpBNg2vV_VqwgGCbFSMH2E",
    "2025_mataderos": "1zK0_h11NYf4bGmdx56rY-7yvX_xIQEHs",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for name, sid in SHEETS.items():
            url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
            try:
                async with session.get(url, proxy=PROXY) as resp:
                    text = await resp.text(errors="ignore")
                    print(f"\n===== {name} HTTP {resp.status} len={len(text)} =====")
                    print(text[:1200])
            except Exception as e:
                print(f"\n===== {name} EXC {type(e).__name__}: {e} =====")
            await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())
