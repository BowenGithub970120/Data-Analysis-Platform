import aiohttp
import asyncio

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0"
URLS = {
    "mercosur": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Precios_Mercosur_MENSUAL.xlsx",
    "international": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Precios_internacionales_MENSUAL.xlsx",
    "industry_indicators": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
}


async def main():
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as s:
        for k, u in URLS.items():
            try:
                r = await s.get(u, timeout=30)
                body = await r.read()
                ctype = r.headers.get("Content-Type", "")
                print(f"{k}: HTTP {r.status} bytes={len(body)} ctype={ctype}")
            except Exception as e:
                print(f"{k}: ERR {type(e).__name__} {e}")


asyncio.run(main())
