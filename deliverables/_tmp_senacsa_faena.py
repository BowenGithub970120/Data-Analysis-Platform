import asyncio
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"
URL = "https://www.senacsa.gov.py/index.php/estadisticas/faena"


async def main():
    timeout = aiohttp.ClientTimeout(total=40)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(URL, proxy=PROXY) as resp:
            body = await resp.text(errors="ignore")
        print(f"len={len(body)}")
        for m in re.finditer(r"faena", body, re.I):
            s = max(0, m.start() - 200)
            ctx = body[s:m.start() + 250].replace("\n", " ")
            print(f"\n[ctx] ...{ctx}...")
        # 所有 href
        links = re.findall(r'href=["\']([^"\']+)["\']', body)
        print("\n--- links ---")
        for l in links:
            if "estad" in l.lower() or "faena" in l.lower() or "descarg" in l.lower() or "download" in l.lower() or ".pdf" in l.lower():
                print("  ", l)


if __name__ == "__main__":
    asyncio.run(main())
