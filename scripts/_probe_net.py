import requests, sys, time
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"}
TO = (10, 20)


def probe(name, url, stream=False, params=None):
    print(f"\n=== PROBE {name} ===")
    for attempt in range(1, 3):
        t = time.time()
        try:
            if stream:
                r = requests.get(url, headers=H, params=params, timeout=TO, stream=True)
                chunk = next(r.iter_content(2048), b"")
                r.close()
                print(f"  try{attempt}: status={r.status_code} time={time.time()-t:.1f}s bytes={len(chunk)}")
                return r.status_code
            else:
                r = requests.get(url, headers=H, params=params, timeout=TO)
                print(f"  try{attempt}: status={r.status_code} time={time.time()-t:.1f}s bytes={len(r.content)}")
                return r.status_code
        except Exception as e:
            print(f"  try{attempt}: FAIL {type(e).__name__}: {str(e)[:120]} time={time.time()-t:.1f}s")
    return None


probe("USDA reports list", "https://mpr.datamart.ams.usda.gov/services/v1.1/reports/")
probe("USDA LMR 2477 History (stream)", "https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2477/History", stream=True)
probe("StatsCan 32100077 zip", "https://www150.statcan.gc.ca/n1/tbl/csv/32100077-eng.zip", stream=True)
probe("MLA report/5 ind4", "https://api-mlastatistics.mla.com.au/report/5", params={"indicatorID": 4, "fromDate": "2025-12-01", "page": 1})
probe("FRED DEXCAUS", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXCAUS")
print("\nDONE")
