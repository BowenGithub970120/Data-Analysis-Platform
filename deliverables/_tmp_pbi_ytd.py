"""验证 Power BI 单月值求和 = 库内累计值。"""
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


async def main():
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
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
        raw = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, q, 5, "ytd-check")
        # 单月聚合
        monthly = {}
        for r in raw:
            y, m, mercado, imp, peso = (r + [None] * 5)[:5]
            if not (isinstance(y, int) and isinstance(m, int) and mercado):
                continue
            monthly.setdefault((y, m, str(mercado).strip()), [0.0, 0.0])
            monthly[(y, m, str(mercado).strip())][0] += imp or 0
            monthly[(y, m, str(mercado).strip())][1] += peso or 0

        # 计算 2026 年 YTD 累计
        ytd = {}
        for (y, m, mercado), (imp, peso) in monthly.items():
            if y != 2026:
                continue
            for mm in range(m, 13):
                ytd.setdefault((mm, mercado), [0.0, 0.0])
                ytd[(mm, mercado)][0] += imp
                ytd[(mm, mercado)][1] += peso

        conn = sqlite3.connect(DB)
        print(f"{'mercado':<18} {'月':>3} {'DB累计dolares':>14} {'PBI累计importe':>14} {'ratio':>8} | {'DB累计pc':>10} {'PBI累计peso':>10} {'ratio':>8}")
        for mercado in ["AFRICA", "ASIA", "MERCOSUR", "OCEANIA", "RESTO DE AMERICA", "RESTO DE EUROPA", "UNION EUROPEA", "USMCA"]:
            for m in [5]:
                dbd = conn.execute(
                    "SELECT value FROM inac_exportacion_mercados WHERE year=2026 AND month=? AND mercado=? AND valor='dolares'",
                    (m, mercado),
                ).fetchone()
                dbp = conn.execute(
                    "SELECT value FROM inac_exportacion_mercados WHERE year=2026 AND month=? AND mercado=? AND valor='pc'",
                    (m, mercado),
                ).fetchone()
                pbi_imp, pbi_peso = ytd.get((m, mercado), [None, None])
                dd = dbd[0] if dbd else None
                dp = dbp[0] if dbp else None
                rd = f"{pbi_imp / dd:.3f}" if dd and pbi_imp else "-"
                rp = f"{pbi_peso / dp:.3f}" if dp and pbi_peso else "-"
                print(f"{mercado:<18} {m:>3} {str(dd):>14} {str(round(pbi_imp,1) if pbi_imp else '-'):>14} {rd:>8} | {str(dp):>10} {str(round(pbi_peso,1) if pbi_peso else '-'):>10} {rp:>8}")
        conn.close()


asyncio.run(main())
