"""查询 Power BI 的 Nivel 1 类别分布，理解口径。"""
import asyncio
import logging
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")
logging.basicConfig(level=logging.WARNING)

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uruguay_adapter import (
    _PBI_EXPO_REPORT,
    _PBI_EXPO_MODEL,
    _pbi_querydata,
    UA,
)
import aiohttp


async def main():
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        c = {"SourceRef": {"Source": "c"}}
        f = {"SourceRef": {"Source": "f"}}

        # 按 Nivel 1 聚合 2025-05 Importe
        q = {
            "Version": 2,
            "From": [
                {"Name": "c", "Entity": "CumplidoEstadistico", "Type": 0},
                {"Name": "f", "Entity": "Fechas", "Type": 0},
            ],
            "Select": [
                {"Column": {"Expression": f, "Property": "Año"}, "Name": "anio"},
                {"Column": {"Expression": f, "Property": "Mes Numero"}, "Name": "mes"},
                {"Column": {"Expression": c, "Property": "Nivel 1"}, "Name": "n1"},
                {
                    "Aggregation": {
                        "Expression": {"Column": {"Expression": c, "Property": "Importe"}},
                        "Function": 0,
                    },
                    "Name": "importe",
                },
            ],
        }
        raw = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, q, 4, "nivel1")
        print("=== Nivel 1 × 2025-05 Importe ===")
        for r in raw:
            y, m, n1, imp = (r + [None] * 4)[:4]
            if y == 2025 and m == 5:
                print(f"  {n1!r}: {imp}")

        # 2025-05 所有 Nivel 1 总和
        tot = sum((r[3] or 0) for r in raw if r[0] == 2025 and r[1] == 5)
        print(f"\n2025-05 全部 Nivel1 Importe 总和 = {tot}")
        print(f"库内 2025-05 Total dolares = 1086221 (不含Total行) / 含Total=1089404")


asyncio.run(main())
