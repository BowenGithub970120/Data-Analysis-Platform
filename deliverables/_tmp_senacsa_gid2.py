import asyncio
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"
MASTER = "1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM"


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(
            f"https://docs.google.com/spreadsheets/d/{MASTER}/htmlview", proxy=PROXY
        ) as resp:
            text = await resp.text(errors="ignore")
    # Find pattern: sheet name near gid. Look for 'gid=' followed by context
    # Try to find entries like {"name":"...","gid":...} or sheet names in links
    for m in re.finditer(r'gid=(\d+)', text):
        s = max(0, m.start() - 200)
        ctx = text[s:m.end() + 200]
        # find a readable name near
        names = re.findall(r'[A-Za-z_]{4,}', ctx)
        print(f"gid={m.group(1)} ctx_names={names[-8:]}")


if __name__ == "__main__":
    asyncio.run(main())
