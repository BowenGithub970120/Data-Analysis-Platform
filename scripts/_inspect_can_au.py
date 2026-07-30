import requests, io, zipfile, csv, json, time
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"}

# --- StatsCan ---
print("=== StatsCan 32100077 ===")
t = time.time()
r = requests.get("https://www150.statcan.gc.ca/n1/tbl/csv/32100077-eng.zip", headers=H, timeout=(10, 20))
print("status", r.status_code, "time", round(time.time()-t, 1), "bytes", len(r.content))
z = zipfile.ZipFile(io.BytesIO(r.content))
print("zip names:", z.namelist())
name = [n for n in z.namelist() if n.endswith(".csv")][0]
text = z.read(name).decode("utf-8-sig")
lines = text.splitlines()
print("header:", lines[0][:300])
rd = csv.DictReader(lines)
rows = list(rd)
print("n rows:", len(rows))
from collections import Counter
print("Farm products:", dict(Counter(x["Farm products"] for x in rows)) )
print("GEO sample:", list(dict(Counter(x["GEO"] for x in rows)).items())[:8])
print("UOM:", dict(Counter(x["UOM"] for x in rows)))
# show a matching row
for x in rows:
    if x["Farm products"].startswith("Cattle for slaughter") and x["GEO"]=="Alberta" and x["UOM"].startswith("Dollars per hundredweight"):
        print("ALBERTA slaughter row sample:", {k:x[k] for k in ("REF_DATE","GEO","UOM","VALUE")})
        break

# --- MLA cache ---
print("\n=== MLA cache (indicator 4) ===")
d = json.load(open("scripts/_mla_cache.json"))
v = d.get("4", [])
print("ind4 rows:", len(v))
from collections import Counter
pcount = Counter(x["calendar_date"][:7] for x in v)
print("periods covered:", sorted(pcount)[:3], "...", sorted(pcount)[-3:], "total_months:", len(pcount))
print("sample row keys:", sorted(v[0].keys()))
print("sample:", v[0])
print("2025-12 present:", "2025-12" in pcount, "n_days_2025_12:", pcount.get("2025-12"))
