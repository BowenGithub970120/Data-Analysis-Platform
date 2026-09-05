"""对比库内 inac_exportacion_mercados 历史数据 vs Power BI 数据，验证口径。"""
import asyncio
import logging
import sqlite3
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

DB = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_uruguay.db"


def db_mercado(year, month):
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT mercado, valor, value FROM inac_exportacion_mercados WHERE year=? AND month=? ORDER BY mercado",
        (year, month),
    ).fetchall()
    conn.close()
    out = {}
    for m, v, val in rows:
        out[(m, v)] = val
    return out


async def pbi_mercado(session, year, month):
    c = {"SourceRef": {"Source": "c"}}
    f = {"SourceRef": {"Source": "f"}}
    q = {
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
    raw = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, q, 5, f"cmp-{year}-{month}")
    out = {}
    for r in raw:
        y, m, mercado, imp, peso = (r + [None] * 5)[:5]
        if y == year and m == month and mercado:
            out[(str(mercado).strip(), "dolares")] = round(imp or 0, 2)
            out[(str(mercado).strip(), "pc")] = round(peso or 0, 2)
    return out


async def main():
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        for (y, m) in [(2025, 5), (2026, 5)]:
            db = db_mercado(y, m)
            pbi = await pbi_mercado(session, y, m)
            print(f"=== {y}-{m:02d} ===")
            print(f"{'mercado':<18} {'DB dolares':>12} {'PBI importe':>12} {'ratio':>8} | {'DB pc':>10} {'PBI peso':>10} {'ratio':>8}")
            for mercado in sorted({k[0] for k in set(db) | set(pbi)}):
                dd = db.get((mercado, "dolares"))
                pd = pbi.get((mercado, "dolares"))
                dpc = db.get((mercado, "pc"))
                ppc = pbi.get((mercado, "pc"))
                rd = f"{pd / dd:.3f}" if dd and pd else "-"
                rp = f"{ppc / dpc:.3f}" if dpc and ppc else "-"
                print(f"{mercado:<18} {str(dd):>12} {str(pd):>12} {rd:>8} | {str(dpc):>10} {str(ppc):>10} {rp:>8}")


asyncio.run(main())
