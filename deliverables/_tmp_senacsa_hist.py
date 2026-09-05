import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"

SHEETS = {
    2024: "1VcUbgzXpRKhcFnKQ7cE5yIeRYEG-rz9l",
    2023: "12Cod48sd01tvkCLWnx3YwCvifThddUoT",
    2022: "1jFxPwwJJtwzOTN87f6eeuo0I5LIf41iJ",
    2021: "15K1EEZlQwn44cRxdaL62dXvnfmzhisne",
    2020: "1lExGHx3I5yf2xddwqTchFpZoEnl_qTKW",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for year, sid in SHEETS.items():
            url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
            try:
                async with session.get(url, proxy=PROXY) as resp:
                    text = await resp.text(errors="ignore")
                print(f"===== {year} (len={len(text)}) =====")
                lines = text.splitlines()
                for i, ln in enumerate(lines[:14]):
                    print(f"{i:3d}| {ln[:160]}")
            except Exception as e:
                print(f"{year} EXC {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
