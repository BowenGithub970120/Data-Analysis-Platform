import requests

# Check IMF WEO for the specific countries in the adapter
countries = "USA,BRA,ARG,AUS,CAN,CHN,EUU,JPN,KOR,MEX,IND,ZAF,NZL,URY,PRY"
url = f"https://www.imf.org/external/datamapper/api/v1/NGDPD/{countries}"
resp = requests.get(url, timeout=15)
data = resp.json()
print("IMF WEO NGDPD - checking 2026 data for target countries:")
for ind_key, ind_val in data['values'].items():
    if not ind_key or ind_key == '':
        continue
    print(f"  Indicator: {ind_key}")
    if ind_val is None:
        print(f"    No data")
        continue
    for country_code, year_data in ind_val.items():
        if not year_data or not isinstance(year_data, dict):
            continue
        if '2026' in year_data:
            print(f"    {country_code}: 2026={year_data['2026']}")
        elif '2025' in year_data:
            print(f"    {country_code}: latest={year_data.get('2025', '?')} (no 2026)")

# Also check PCPI (CPI)
print("\nIMF WEO PCPI - checking 2026 data:")
url2 = f"https://www.imf.org/external/datamapper/api/v1/PCPI/{countries}"
resp2 = requests.get(url2, timeout=15)
data2 = resp2.json()
for ind_key, ind_val in data2['values'].items():
    if not ind_key or ind_key == '':
        continue
    print(f"  Indicator: {ind_key}")
    if ind_val is None:
        print(f"    No data")
        continue
    for country_code, year_data in ind_val.items():
        if not year_data or not isinstance(year_data, dict):
            continue
        if '2026' in year_data:
            print(f"    {country_code}: 2026={year_data['2026']}")
        elif '2025' in year_data:
            print(f"    {country_code}: latest={year_data.get('2025', '?')} (no 2026)")
