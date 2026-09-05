import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"
MASTER = "1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM"
GIDS = ["0", "1502488421", "1152706097", "201753672", "786701814", "1873907562", "1349155091"]


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for gid in GIDS:
            url = f"https://docs.google.com/spreadsheets/d/{MASTER}/export?format=csv&gid={gid}"
            try:
                async with session.get(url, proxy=PROXY) as resp:
                    text = await resp.text(errors="ignore")
                head = text[:120].replace("\n", " | ")
                has_faena = "FAENA" in text.upper() and "TITULO" in text.upper()
                print(f"gid={gid} len={len(text)} FAENA_CATALOG={has_faena} head={head!r}")
            except Exception as e:
                print(f"gid={gid} EXC {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
