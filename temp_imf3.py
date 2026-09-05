import requests

# Check IMF WEO PCPI for target countries
countries = "USA,BRA,ARG,AUS,CAN,CHN,EUU,JPN,KOR,MEX,IND,ZAF,NZL,URY,PRY"
for indicator in ["PCPI", "LP", "NGSD_NGDP", "NGDP_RPCH"]:
    url = f"https://www.imf.org/external/datamapper/api/v1/{indicator}/{countries}"
    resp = requests.get(url, timeout=15)
    data = resp.json()
    print(f"IMF WEO {indicator}:")
    if "values" not in data:
        print(f"  ERROR: no 'values' key, keys={list(data.keys())}")
        continue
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
