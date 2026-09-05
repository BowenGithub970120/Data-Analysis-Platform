"""查询 EXPO Power BI 报告的 Mercado 维度数据。"""
import asyncio
import json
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


async def probe():
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        c = {"SourceRef": {"Source": "c"}}
        f = {"SourceRef": {"Source": "f"}}

        # 1) Mercado 去重值
        q1 = {
            "Version": 2,
            "From": [{"Name": "c", "Entity": "CumplidoEstadistico", "Type": 0}],
            "Select": [{"Column": {"Expression": c, "Property": "Mercado"}, "Name": "m"}],
        }
        raw1 = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, q1, 1, "mercados")
        seen = {}
        for r in raw1:
            v = str(r[0]) if r and r[0] is not None else ""
            seen[v] = seen.get(v, 0) + 1
        print("=== Mercado 值分布 ===")
        for k, v in sorted(seen.items()):
            print(f"  {k!r}: {v}")

        # 2) 按 (Año, Mes, Mercado) 聚合 Importe + Peso Canal（join Fechas）
        q2 = {
            "Version": 2,
            "From": [
                {"Name": "c", "Entity": "CumplidoEstadistico", "Type": 0},
                {"Name": "f", "Entity": "Fechas", "Type": 0},
            ],
            "Select": [
                {"Column": {"Expression": f, "Property": "Año"}, "Name": "anio"},
                {"Column": {"Expression": f, "Property": "Mes Numero"}, "Name": "mes"},
                {"Column": {"Expression": c, "Property": "Mercado"}, "Name": "mercado"},
                {
                    "Aggregation": {
                        "Expression": {"Column": {"Expression": c, "Property": "Importe"}},
                        "Function": 0,
                    },
                    "Name": "importe",
                },
                {
                    "Aggregation": {
                        "Expression": {"Column": {"Expression": c, "Property": "Peso Canal"}},
                        "Function": 0,
                    },
                    "Name": "peso",
                },
            ],
            "Where": [
                {
                    "Condition": {
                        "Comparison": {
                            "ComparisonKind": 0,
                            "Left": {"Column": {"Expression": c, "Property": "Nivel 1"}},
                            "Right": {"Literal": {"Value": "'CARNE BOVINA'"}},
                        }
                    }
                }
            ],
        }
        raw2 = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, q2, 5, "mercado-agg")
        print(f"\n=== 按市场聚合 rows={len(raw2)} ===")
        # 打印 2026 年最近数据
        rows26 = [r for r in raw2 if r and isinstance(r[0], int) and r[0] >= 2026]
        for r in sorted(rows26, key=lambda x: (x[0] or 0, x[1] or 0))[-30:]:
            print(f"  {r}")


asyncio.run(probe())
