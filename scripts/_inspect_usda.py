import requests, json, time
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"}
t = time.time()
r = requests.get("https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2477/History", headers=H, timeout=(10, 20))
print("status", r.status_code, "time", round(time.time()-t, 1), "bytes", len(r.content))
j = r.json()
print("top keys:", list(j.keys()) if isinstance(j, dict) else type(j))
results = j.get("results", j) if isinstance(j, dict) else j
print("n results:", len(results))
if results:
    sample = results[0]
    print("sample keys:", sorted(sample.keys()))
    from collections import Counter
    for fld in ("class_description", "selling_basis_desc", "grade_description", "grade", "sex", " domestic_export_desc"):
        vals = Counter(str(x.get(fld)) for x in results if isinstance(x, dict))
        print(f"  {fld!r}: {dict(vals)}")
    # sample 2025-12 records
    dec = [x for x in results if isinstance(x, dict) and str(x.get("report_date", "")).endswith("2025") and str(x.get("report_date","")).startswith("12/")]
    print("2025-12-ish sample (first 3):")
    for x in dec[:3]:
        print("   ", {k: x.get(k) for k in ("report_date","class_description","selling_basis_desc","grade_description","weighted_avg_price","head_count")})
