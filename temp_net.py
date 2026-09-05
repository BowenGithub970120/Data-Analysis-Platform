import requests, aiohttp, asyncio, time

# Check IMF WEO accessibility
print("=== IMF WEO Network Check ===")
urls = [
    "https://www.imf.org/external/datamapper/api/v1/NGDPD/USA,BRA,ARG,AUS,CAN,CHN,EUU,JPN,KOR,MEX,IND,ZAF,NZL,URY,PRY",
]
for url in urls:
    try:
        resp = requests.get(url, timeout=15)
        print(f"IMF WEO: HTTP {resp.status_code}, content-length={len(resp.text)}")
        if resp.status_code == 200:
            data = resp.json()
            years = set()
            for ind_key, ind_val in data.get("values", {}).items():
                for country, year_data in ind_val.items():
                    if isinstance(year_data, dict):
                        years.update(year_data.keys())
            years = sorted(years, key=lambda x: int(x) if x.isdigit() else 0)
            print(f"  Years in response: {years[-5:] if len(years) > 5 else years}")
    except Exception as e:
        print(f"IMF WEO: FAILED - {e}")

# Check MLA accessibility
print("\n=== MLA Network Check ===")
urls = [
    "https://api-mlastatistics.mla.com.au/report/1",
    "https://api-mlastatistics.mla.com.au/report/7",
]
for url in urls:
    try:
        resp = requests.get(url, timeout=15)
        print(f"MLA: HTTP {resp.status_code}, content-length={len(resp.text)}")
        if resp.status_code == 200:
            data = resp.json()
            print(f"  Response keys: {list(data.keys())[:5]}")
    except Exception as e:
        print(f"MLA: FAILED - {e}")
