"""探测 CumplidoEstadistico 实体的候选字段。"""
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

CANDIDATE_FIELDS = [
    "Mercado",
    "mercado",
    "Destino",
    "País",
    "Pais",
    "Nivel 1",
    "Nivel 2",
    "Nivel 3",
    "Nivel 4",
    "Importe",
    "Cantidad",
    "Peso",
    "Peso Canal",
    "Toneladas",
    "Producto",
    "Especie",
    "Año",
    "Mes Numero",
    "Mes",
]


async def probe():
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        c = {"SourceRef": {"Source": "c"}}
        for field in CANDIDATE_FIELDS:
            query = {
                "Version": 2,
                "From": [{"Name": "c", "Entity": "CumplidoEstadistico", "Type": 0}],
                "Select": [
                    {"Column": {"Expression": c, "Property": field}, "Name": "f"},
                ],
            }
            raw = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, query, 1, f"probe-{field}")
            if raw:
                # 打印前 3 行去重值
                seen = set()
                uniq = []
                for r in raw:
                    v = str(r[0]) if r and r[0] is not None else ""
                    if v and v not in seen:
                        seen.add(v)
                        uniq.append(v)
                    if len(uniq) >= 5:
                        break
                print(f"OK  {field}: rows={len(raw)} sample={uniq[:5]}")
            else:
                print(f"ERR {field}")


asyncio.run(probe())
