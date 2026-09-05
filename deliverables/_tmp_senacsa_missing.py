import asyncio
import csv
import io
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"
MASTER = "1dRUndkyyCidunm14Q5toXuY80aj0pAyQ6aRLrT5CkuM"
MASTER_GID = "201753672"

MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


def _num(s):
    if s is None:
        return None
    s = re.sub(r"[^0-9\.\-]", "", str(s).replace(",", ""))
    try:
        return float(s)
    except ValueError:
        return None


def _find_total_idx(rows):
    for r in rows:
        norm = [(c or "").strip().upper() for c in r]
        if "TOTAL" in norm and "NOVILLO" in norm:
            return norm.index("TOTAL")
    return None


def _parse_sheet(text, year):
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader]
    total_idx = _find_total_idx(rows)
    out = {}
    for i, r in enumerate(rows):
        norm = [(c or "").strip().upper() for c in r]
        month = None
        for c in norm[:2]:
            if c.lower() in MONTHS:
                month = MONTHS[c.lower()]
                break
        if month is None:
            continue
        heads = _num(r[total_idx]) if len(r) > total_idx else None
        kg = _num(r[total_idx + 1]) if len(r) > total_idx + 1 else None
        out[month] = (i, heads, kg)
    return out


def _discover_sheets(catalog_text):
    reader = csv.reader(io.StringIO(catalog_text))
    header = next(reader, None)
    idx = {name.strip().upper(): i for i, name in enumerate(header or [])}
    by_year = {}
    for r in reader:
        if len(r) <= max(idx.values()):
            continue
        tipo = (r[idx["TIPO"]] or "").upper()
        titulo = (r[idx["TITULO"]] or "").upper()
        if "FAENA" not in tipo:
            continue
        if "BOVINOS" not in titulo or "FINALIDAD" not in titulo:
            continue
        try:
            year = int(r[idx["ANO"]])
        except (ValueError, TypeError):
            continue
        periodo = (r[idx["PERIODO"]] or "").strip().upper()
        url = (r[idx["URL"]] or "").strip()
        m = re.search(r"/d/([A-Za-z0-9_-]+)", url)
        if not m:
            continue
        sid = m.group(1)
        cur = by_year.get(year)
        if cur is None or periodo > cur[0]:
            by_year[year] = (periodo, sid)
    return by_year


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(
            f"https://docs.google.com/spreadsheets/d/{MASTER}/export?format=csv&gid={MASTER_GID}", proxy=PROXY
        ) as resp:
            catalog = await resp.text(errors="ignore")
        sheets = _discover_sheets(catalog)
        for year in sorted(sheets):
            periodo, sid = sheets[year]
            async with session.get(
                f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv", proxy=PROXY
            ) as resp:
                text = await resp.text(errors="ignore")
            parsed = _parse_sheet(text, year)
            missing = [m for m in range(1, 13) if m not in parsed]
            print(f"{year} [{periodo}] months={sorted(parsed)} missing={missing}")
            for m in sorted(parsed):
                i, h, kg = parsed[m]
                if h is None:
                    print(f"    month {m:02d} row {i}: heads=None (parse skip)")


if __name__ == "__main__":
    asyncio.run(main())
