import json, os
p = r'c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\_whitelist_auto_expired.json'
if os.path.exists(p):
    d = json.load(open(p, encoding='utf-8'))
    print('auto_expired entries:')
    for e in d.get('auto_expired', []):
        print(f"  {e['key']}: ceiling={e.get('stagnation_ceiling')} observed={e.get('observed_max_date')} expired_at={e.get('expired_at')}")
else:
    print('no ledger file')
