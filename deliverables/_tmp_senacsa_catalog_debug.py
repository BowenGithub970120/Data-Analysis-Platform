import asyncio
import csv
import io
import aiohttp

PROXY = "http://127.0.0.1:17891"
MASTER = "1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM"


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(
            f"https://docs.google.com/spreadsheets/d/{MASTER}/export?format=csv", proxy=PROXY
        ) as resp:
            catalog = await resp.text(errors="ignore")
    reader = csv.reader(io.StringIO(catalog))
    header = next(reader, None)
    print("HEADER:", header)
    print("len(header):", len(header) if header else None)
    # find FAENA rows
    for i, r in enumerate(reader):
        if i > 200:
            break
        joined = " ".join(r).upper()
        if "FAENA" in joined and "BOVINOS" in joined:
            print(f"row {i}: len={len(r)}")
            for j, c in enumerate(r):
                print(f"   [{j}] {c[:80]!r}")
            if i > 120:
                break


if __name__ == "__main__":
    asyncio.run(main())
