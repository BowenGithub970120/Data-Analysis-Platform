import requests

# Check MLA report/7 - global cattle prices (should be the most recent)
url = "https://api-mlastatistics.mla.com.au/report/7?fromDate=2026-01-01&toDate=2026-08-29"
resp = requests.get(url, timeout=15)
print(f"MLA report/7 status: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    rows = data.get("data", [])
    print(f"  Total rows: {len(rows)}")
    if rows:
        # Get date field
        date_val = rows[0].get("indicator_date") or rows[0].get("result_date") or rows[0].get("calendar_date") or rows[0].get("report_date")
        print(f"  Sample row: {rows[0]}")
        # Find max date
        max_date = max(rows, key=lambda x: str(x.get("indicator_date") or x.get("result_date") or x.get("calendar_date") or x.get("report_date") or ""))
        print(f"  Max date field: {max_date}")
