import aiohttp
import asyncio
import re

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0"

URLS = [
    "https://www.magyp.gob.ar/sitio/areas/bovinos/",
    "https://www.magyp.gob.ar/sitio/areas/bovinos/precios/",
    "https://www.magyp.gob.ar/sitio/areas/bovinos/informacion_interes/",
    "https://www.magyp.gob.ar/sitio/areas/bovinos/informacion_interes/informes/",
    "https://www.magyp.gob.ar/sitio/areas/bovinos/modelos/",
]


async def main():
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as s:
        for u in URLS:
            try:
                r = await s.get(u, timeout=30)
                body = await r.read()
                text = body.decode("utf-8", errors="ignore")
                links = re.findall(r'href=["\']([^"\']+)["\']', text)
                xls = [l for l in links if re.search(r"\.(xlsx|xls)(\?|$)", l, re.I)]
                print(f"== {u} HTTP {r.status} bytes={len(body)} xls_links={len(xls)}")
                for l in xls[:30]:
                    print("   XLS:", l)
                for kw in ["mercosur", "internacional", "comparativ", "precio"]:
                    hits = [l for l in links if kw in l.lower()]
                    if hits:
                        print(f"   [{kw}]", hits[:8])
            except Exception as e:
                print(f"{u}: ERR {type(e).__name__} {e}")


asyncio.run(main())
