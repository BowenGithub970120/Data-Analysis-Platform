"""深挖 SIAP nube 与 SENACSA faena 统计子页，找真实数据文件。"""
import asyncio
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"

MEX = {
    "siap_nube_pecuario": "https://nube.agricultura.gob.mx/cierre_pecuario/",
    "siap_nube_root": "https://nube.agricultura.gob.mx/",
    "siap_pecuaria": "https://nube.agricultura.gob.mx/index.php/pecuaria",
}
PAR = {
    "senacsa_faena": "https://www.senacsa.gov.py/index.php/estadisticas/faena",
    "senacsa_busca": "https://www.senacsa.gov.py/index.php/estadisticas",
}


async def probe(session, name, url):
    try:
        async with session.get(url, proxy=PROXY, timeout=aiohttp.ClientTimeout(total=40)) as resp:
            body = await resp.read()
            ctype = resp.headers.get("Content-Type", "")
            print(f"[{name}] HTTP {resp.status} type={ctype} bytes={len(body)}")
            text = body.decode("utf-8", errors="ignore")
            links = re.findall(r'href=["\']([^"\']+)["\']', text)
            data_links = [l for l in links if re.search(r"\.(xlsx|xls|csv|zip)(\?|$)", l, re.I)]
            print(f"    links={len(links)} data_links={len(data_links)}")
            for l in data_links[:25]:
                print(f"      DATA: {l}")
            # 找 faena/sacrificio/bovino 上下文
            for kw in ["faena", "sacrificio", "bovino", "matanza"]:
                cnt = text.lower().count(kw)
                print(f"    kw[{kw}]={cnt}")
    except Exception as e:
        print(f"[{name}] EXC {type(e).__name__}: {e}")
    await asyncio.sleep(0.5)


async def main():
    timeout = aiohttp.ClientTimeout(total=40)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for name, url in {**MEX, **PAR}.items():
            await probe(session, name, url)


if __name__ == "__main__":
    asyncio.run(main())