import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"
MASTER = "1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM"


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for proxy in [None, PROXY]:
            try:
                url = f"https://docs.google.com/spreadsheets/d/{MASTER}/export?format=csv"
                async with session.get(url, proxy=proxy) as resp:
                    print(f"proxy={proxy} HTTP {resp.status} type={resp.headers.get('Content-Type')}")
                    text = await resp.text(errors="ignore")
                    print(f"len={len(text)}")
                    print(text[:2000])
                break
            except Exception as e:
                print(f"proxy={proxy} EXC {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
