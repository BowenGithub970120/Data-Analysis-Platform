import requests

# MLA report/1 - exports - latest data
url = "https://api-mlastatistics.mla.com.au/report/1?fromDate=2026-01-01&toDate=2026-08-25"
resp = requests.get(url, timeout=15)
print(f"MLA report/1 status: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    rows = data.get("data", [])
    print(f"  Total rows: {len(rows)}")
    if rows:
        # Find max date
        dates = []
        for r in rows:
            d = r.get("result_date") or r.get("indicator_date") or r.get("calendar_date") or r.get("report_date")
            if d:
                dates.append(str(d))
        if dates:
            print(f"  Max date: {max(dates)}")
            print(f"  Sample: {rows[0]}")
elif resp.status_code == 500:
    print(f"  Error: {resp.text}")
