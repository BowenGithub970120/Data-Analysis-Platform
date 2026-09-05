"""对比 IPEA 库内 vs 上游最新日期，确认是否需要刷新。"""
import asyncio
import sqlite3
import httpx

BASE = "http://www.ipeadata.gov.br/api/odata4"
SERIES = {
    "ipea_abate12_abpebo12": "ABATE12_ABPEBO12",
    "ipea_abate12_abpebv12": "ABATE12_ABPEBV12",
    "ipea_abate12_abpeno12": "ABATE12_ABPENO12",
    "ipea_abate12_abpeva12": "ABATE12_ABPEVA12",
    "ipea_abate12_abqubo12": "ABATE12_ABQUBO12",
    "ipea_abate12_abqubv12": "ABATE12_ABQUBV12",
    "ipea_abate12_abquno12": "ABATE12_ABQUNO12",
    "ipea_abate12_abquva12": "ABATE12_ABQUVA12",
    "ipea_deral12_prbgo12": "DERAL12_PRBGO12",
    "ipea_ifs12_beefb12": "IFS12_BEEFB12",
}

DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_brazil.db"


async def main():
    conn = sqlite3.connect(DB)
    async with httpx.AsyncClient(timeout=30.0) as client:
        for tbl, code in SERIES.items():
            try:
                r = await client.get(f"{BASE}/ValoresSerie(SERCODIGO='{code}')")
                if r.status_code != 200:
                    print(f"[{tbl}] HTTP {r.status_code}")
                    continue
                values = r.json().get("value", [])
                up_max = max((v.get("VALDATA", "")[:10] for v in values if v.get("VALDATA")), default="")
                db_max = conn.execute(f'SELECT MAX(refdate) FROM "{tbl}"').fetchone()[0]
                db_cnt = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
                flag = "OK" if db_max == up_max else "MISMATCH"
                print(f"[{tbl}] db_max={db_max} up_max={up_max} rows={db_cnt} {flag}")
            except Exception as e:
                print(f"[{tbl}] EXC {type(e).__name__}: {str(e)[:120]}")
            await asyncio.sleep(0.4)
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())