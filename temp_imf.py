import requests

# Check IMF WEO data structure
url = "https://www.imf.org/external/datamapper/api/v1/NGDPD/USA,BRA,ARG,AUS,CAN,CHN,EUU,JPN,KOR,MEX,IND,ZAF,NZL,URY,PRY"
resp = requests.get(url, timeout=15)
data = resp.json()
print("IMF WEO response structure:")
print(f"  Top-level keys: {list(data.keys())}")
if "values" in data:
    print(f"  Values keys: {list(data['values'].keys())}")
    # Check a sample indicator
    sample_ind = list(data['values'].keys())[0]
    sample_countries = data['values'][sample_ind]
    print(f"  Sample indicator: {sample_ind}")
    print(f"  Countries: {list(sample_countries.keys())[:3]}")
    sample_country = list(sample_countries.keys())[0]
    years = sample_countries[sample_country]
    print(f"  Sample country {sample_country}: years={list(years.keys())[-10:]}")
    # Check for 2026 data
    has_2026 = False
    for ind_key, ind_val in data['values'].items():
        for country, year_data in ind_val.items():
            if isinstance(year_data, dict):
                if '2026' in year_data:
                    has_2026 = True
                    print(f"  Found 2026 in {ind_key}/{country}: {year_data.get('2026')}")
                    break
        if has_2026:
            break
    if not has_2026:
        print("  NO 2026 data found in NGDPD")
    # Check latest years
    all_years = set()
    for ind_key, ind_val in data['values'].items():
        for country, year_data in ind_val.items():
            if isinstance(year_data, dict):
                all_years.update(year_data.keys())
    all_years = sorted(all_years, key=lambda x: int(x) if x.isdigit() else 0)
    print(f"  All years in response: {all_years[-10:]}")
