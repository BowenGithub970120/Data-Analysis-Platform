import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"
SHEETS = {2020: "1lExGHx3I5yf2xddwqTchFpZoEnl_qTKW", 2021: "15K1EEZlQwn44cRxdaL62dXvnfmzhisne"}


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for year, sid in SHEETS.items():
            url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
            async with session.get(url, proxy=PROXY) as resp:
                text = await resp.text(errors="ignore")
            lines = text.splitlines()
            print(f"===== {year} =====")
            for i, ln in enumerate(lines):
                if any(k in ln.lower() for k in ["septiembre", "setiembre", "sep"]):
                    print(f"{i:3d}| {ln[:200]}")


if __name__ == "__main__":
    asyncio.run(main())
