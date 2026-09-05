import asyncio
import csv
import io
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


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for year, sid in SHEETS.items():
            url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
            async with session.get(url, proxy=PROXY) as resp:
                text = await resp.text(errors="ignore")
            reader = csv.reader(io.StringIO(text))
            rows = [r for r in reader]
            total_idx = None
            print(f"\n=== {year} ===")
            for i, r in enumerate(rows):
                norm = [(c or "").strip().upper() for c in r]
                if total_idx is None and "TOTAL" in norm:
                    total_idx = norm.index("TOTAL")
                    print(f"  row {i}: total_idx={total_idx} norm={norm[:18]}")
                    continue
                if total_idx is None:
                    continue
                month = None
                for c in norm[:2]:
                    if c.lower() in MONTHS:
                        month = MONTHS[c.lower()]
                        break
                if month is None:
                    continue
                heads_raw = r[total_idx] if len(r) > total_idx else "<missing>"
                kg_raw = r[total_idx + 1] if len(r) > total_idx + 1 else "<missing>"
                print(f"  row {i}: month={month} heads_raw={heads_raw!r} -> {num(heads_raw)} kg_raw={kg_raw!r} -> {num(kg_raw)}")


if __name__ == "__main__":
    asyncio.run(main())
