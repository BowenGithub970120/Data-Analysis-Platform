"""用正确端点测试 IPEA OData API 可达性 + 最新数据日期。"""
import asyncio
import httpx

BASE = "http://www.ipeadata.gov.br/api/odata4"
SERIES = {
    "ABATE12_ABPEBO12": "ipea_abate12_abpebo12",
    "IFS12_BEEFB12": "ipea_ifs12_beefb12",
    "DERAL12_PRBGO12": "ipea_deral12_prbgo12",
}


async def main():
    for proxy in [None, "http://127.0.0.1:17891"]:
        print(f"----- proxy={proxy} -----")
        async with httpx.AsyncClient(timeout=30.0, proxy=proxy) as client:
            for code, tbl in SERIES.items():
                url = f"{BASE}/ValoresSerie(SERCODIGO='{code}')"
                try:
                    r = await client.get(url)
                    print(f"[{tbl}] HTTP {r.status_code}")
                    if r.status_code == 200:
                        data = r.json()
                        values = data.get("value", [])
                        if values:
                            dates = [v.get("VALDATA", "")[:10] for v in values if v.get("VALDATA")]
                            print(f"    rows={len(values)} max={max(dates)} min={min(dates)}")
                        else:
                            print(f"    empty value list: {str(data)[:200]}")
                    else:
                        print(f"    body: {r.text[:200]}")
                except Exception as e:
                    print(f"[{tbl}] EXC {type(e).__name__}: {str(e)[:150]}")
                await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())