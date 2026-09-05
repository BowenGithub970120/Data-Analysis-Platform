import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"

SHEETS = {
    2025: "10YYfl38oSlFpBNg2vV_VqwgGCbFSMH2E",
    2026: "12iiYC9MI7fBpqKCMJPuUSzEcny9IUxS0",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for year, sid in SHEETS.items():
            url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
            async with session.get(url, proxy=PROXY) as resp:
                text = await resp.text(errors="ignore")
            print(f"===== {year} (len={len(text)}) =====")
            lines = text.splitlines()
            for i, ln in enumerate(lines[:40]):
                print(f"{i:3d}| {ln[:200]}")


if __name__ == "__main__":
    asyncio.run(main())
