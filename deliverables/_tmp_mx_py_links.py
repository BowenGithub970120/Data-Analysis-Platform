"""抓取 Mexico SIAP / Paraguay SENACSA 页面，提取数据文件链接（xlsx/csv/pdf/zip）。"""
import asyncio
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"

URLS = {
    "mexico_siap_cierre": "https://www.gob.mx/siap/articulos/cierre-pecuario",
    "mexico_siap_bovinos": "https://www.gob.mx/siap/articulos/produccion-pecuaria-bovinos",
    "paraguay_senacsa_est": "https://www.senacsa.gov.py/estadisticas",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=45)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for name, url in URLS.items():
            try:
                async with session.get(url, proxy=PROXY) as resp:
                    body = await resp.text(errors="ignore")
                print(f"\n===== {name} ({len(body)} chars) =====")
                # 找链接
                links = re.findall(r'href=["\']([^"\']+)["\']', body)
                data_links = [l for l in links if re.search(r"\.(xlsx|xls|csv|zip|pdf)(\?|$)", l, re.I)]
                print(f"total links={len(links)} data_links={len(data_links)}")
                for l in data_links[:40]:
                    print(f"  {l}")
                # 找关键词上下文
                for kw in ["sacrificio", "bovino", "matanza", "faena", "slaughter", "cierre", "produccion pecuaria"]:
                    for m in re.finditer(kw, body, re.I):
                        s = max(0, m.start() - 120)
                        ctx = body[s:m.start() + 120].replace("\n", " ")
                        print(f"  [ctx:{kw}] ...{ctx}...")
                        break
            except Exception as e:
                print(f"[{name}] EXC {type(e).__name__}: {e}")
            await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())
