import requests

# MLA report/7 - global cattle prices with valid date range
# The adapter has a TO_DATE_LAG_DAYS=8, so try with a past date
url = "https://api-mlastatistics.mla.com.au/report/7?countryID=AUS&fromDate=2026-07-01&toDate=2026-08-25"
resp = requests.get(url, timeout=15)
print(f"MLA report/7 status: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    rows = data.get("data", [])
    print(f"  Total rows: {len(rows)}")
    if rows:
        print(f"  Sample row: {rows[0]}")
        # Find max date
        dates = []
        for r in rows:
            d = r.get("indicator_date") or r.get("result_date") or r.get("calendar_date") or r.get("report_date")
            if d:
                dates.append(str(d))
        if dates:
            print(f"  Max date: {max(dates)}")
elif resp.status_code == 500:
    print(f"  Error: {resp.text}")
