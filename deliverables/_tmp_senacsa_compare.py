import asyncio
import csv
import io
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"
MATADEROS_2025 = "1zK0_h11NYf4bGmdx56rY-7yvX_xIQEHs"
FINALIDAD_2025 = "10YYfl38oSlFpBNg2vV_VqwgGCbFSMH2E"

MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


def num(s):
    if s is None:
        return None
    s = re.sub(r"[^0-9\.\-]", "", str(s).replace(",", ""))
    try:
        return float(s)
    except ValueError:
        return None


async def fetch(session, sid):
    url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
    async with session.get(url, proxy=PROXY) as resp:
        return await resp.text(errors="ignore")


def parse_mataderos(text):
    """mataderos 表：SEGÚN MES Y CATEGORIA 部分，TOTAL Bovinos 列。"""
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader]
    out = {}
    in_month_section = False
    for r in rows:
        norm = [(c or "").strip().upper() for c in r]
        joined = " ".join(norm)
        if "SEGÚN MES Y CATEGORIA" in joined or "SEGUN MES Y CATEGORIA" in joined:
            in_month_section = True
            continue
        if not in_month_section:
            continue
        month = None
        for c in norm[:2]:
            if c.lower() in MONTHS:
                month = MONTHS[c.lower()]
                break
        if month is None:
            continue
        # 行: [Mes, Cantidad de Matadero, Novillo, Toro, Vaca, Total Bovinos, Kilos]
        # TOTAL Bovinos at index 5, Kilos at index 6
        heads = num(r[5]) if len(r) > 5 else None
        kg = num(r[6]) if len(r) > 6 else None
        out[month] = {"heads": heads, "kg": kg}
    return out


def parse_finalidad(text):
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader]
    total_idx = None
    out = {}
    for r in rows:
        norm = [(c or "").strip().upper() for c in r]
        if total_idx is None:
            if "TOTAL" in norm:
                total_idx = norm.index("TOTAL")
            continue
        month = None
        for c in norm[:2]:
            if c.lower() in MONTHS:
                month = MONTHS[c.lower()]
                break
        if month is None:
            continue
        heads = num(r[total_idx]) if len(r) > total_idx else None
        kg = num(r[total_idx + 1]) if len(r) > total_idx + 1 else None
        out[month] = {"heads": heads, "kg": kg}
    return out


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        fin = parse_finalidad(await fetch(session, FINALIDAD_2025))
        mat = parse_mataderos(await fetch(session, MATADEROS_2025))
    print("month | finalidad_heads | mataderos_heads | SUM | DB_2025")
    db = {1: 171898, 2: 154262, 3: 167774, 4: 181160, 5: 191692, 6: 170319,
          7: 187764, 8: 182411, 9: 185686, 10: 207405, 11: 192539, 12: 221213}
    for m in range(1, 13):
        f = fin.get(m, {}).get("heads")
        mt = mat.get(m, {}).get("heads")
        s = (f or 0) + (mt or 0)
        print(f"{m:5d} | {f} | {mt} | {s} | {db[m]}")


if __name__ == "__main__":
    asyncio.run(main())
