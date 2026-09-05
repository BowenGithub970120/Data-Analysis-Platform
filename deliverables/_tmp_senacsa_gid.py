import asyncio
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"
MASTER = "1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM"


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        # Try gviz/tq metadata to enumerate sheets
        for url in [
            f"https://docs.google.com/spreadsheets/d/{MASTER}/htmlview",
            f"https://docs.google.com/spreadsheets/d/{MASTER}/edit?usp=sharing",
        ]:
            try:
                async with session.get(url, proxy=PROXY) as resp:
                    text = await resp.text(errors="ignore")
                print(f"=== {url} len={len(text)} ===")
                # find gid occurrences with sheet names
                gids = re.findall(r'gid=(\d+)', text)
                print("gids:", list(dict.fromkeys(gids))[:30])
                # find sheet names
                names = re.findall(r'FAENA[_A-Z]*', text.upper())
                print("FAENA names:", list(dict.fromkeys(names))[:20])
                break
            except Exception as e:
                print(f"EXC {url}: {type(e).__name__} {e}")


if __name__ == "__main__":
    asyncio.run(main())
