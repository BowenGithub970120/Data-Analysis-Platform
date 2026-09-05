import asyncio
import aiohttp
import json

URL = "https://gsx2json.com/api?id=1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM&sheet=FAENA_INDUSTRIALIZACION&columns=false"


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(URL) as resp:
            data = await resp.json()
    rows = data.get("rows", [])
    print(f"total rows={len(rows)}")
    for r in rows:
        print(f"  ID={r.get('ID')} ANO={r.get('ANO')} PERIODO={r.get('PERIODO')} TIPO={r.get('TIPO')}")
        print(f"      TITULO={r.get('TITULO')}")
        print(f"      URL={r.get('URL')}")


if __name__ == "__main__":
    asyncio.run(main())
