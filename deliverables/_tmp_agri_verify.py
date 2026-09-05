import sqlite3
conn = sqlite3.connect(r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_europe.db')
for dc in ['begin_date','end_date']:
    mx = conn.execute(f'SELECT MAX({dc}) FROM agridata_raw_milk_prices').fetchone()[0]
    mn = conn.execute(f'SELECT MIN({dc}) FROM agridata_raw_milk_prices').fetchone()[0]
    print(f'agridata_raw_milk_prices {dc}: min={mn} max={mx}')
conn.close()
