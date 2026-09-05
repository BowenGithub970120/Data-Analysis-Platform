import asyncio
import csv
import io
import sqlite3
import os
import re
import aiohttp

PROXY = "http://127.0.0.1:17891"

SHEETS = {
    2025: "10YYfl38oSlFpBNg2vV_VqwgGCbFSMH2E",
    2026: "12iiYC9MI7fBpqKCMJPuUSzEcny9IUxS0",
}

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


def parse_finalidad(text: str) -> dict[int, dict]:
    """解析 FAENA DE BOVINOS EN FRIGORIFICOS POR FINALIDAD CSV。
    定位含 'TOTAL' 的表头行 → TOTAL 列索引；数据行按月名识别。"""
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
        # 数据行：任一前 2 列为西班牙语月名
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
        for year, sid in SHEETS.items():
            url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
            async with session.get(url, proxy=PROXY) as resp:
                text = await resp.text(errors="ignore")
            parsed = parse_finalidad(text)
            print(f"=== {year} parsed months: {sorted(parsed.keys())} ===")
            for m in sorted(parsed):
                print(f"  {m:02d}: heads={parsed[m]['heads']} kg={parsed[m]['kg']}")

    # 对比库内现有数据
    p = os.path.join(r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global", "cattle_paraguay.db")
    conn = sqlite3.connect(p)
    rows = conn.execute("SELECT date, head_count, carcass_weight_kg FROM paraguay_slaughter ORDER BY date").fetchall()
    print("\n=== current paraguay_slaughter (2025) ===")
    for d, h, w in rows:
        if d >= "2025-01-01":
            print(f"  {d}: heads={h} kg={w}")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
