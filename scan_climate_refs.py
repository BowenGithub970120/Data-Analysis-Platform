import sqlite3, os, re, glob

# 1. climate.db tables with data
climate_path = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_climate.db"
conn = sqlite3.connect(climate_path)
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '\\_%' ESCAPE '\\' ORDER BY name")
climate_tables = []
for (t,) in cursor.fetchall():
    cursor.execute(f'SELECT COUNT(*) FROM "{t}"')
    cnt = cursor.fetchone()[0]
    if cnt > 0:
        climate_tables.append((t, cnt))
conn.close()

print("=== climate.db tables with data ===")
for t, cnt in climate_tables:
    print(f"  {t} ({cnt} rows)")

# 2. Search for each table in src/
print("\n=== Searching for references in src/ ===")
src_dir = r"C:\Users\Scarcity\Desktop\Data-analysis\src"

# Tables with known API endpoints (gee_ndvi, grace_tws, us_pdsi_state, pasture_spei, pasture_ndvi)
# Tables referenced in climate-aggregator.ts and climate-extra-aggregator.ts
for t, cnt in climate_tables:
    if t in ('fetch_state', 'crawl_checkpoint'):
        continue
    refs = []
    for root, dirs, files in os.walk(src_dir):
        if 'node_modules' in root or '.git' in root:
            continue
        for f in files:
            if f.endswith(('.ts', '.vue', '.js')):
                filepath = os.path.join(root, f)
                try:
                    with open(filepath, 'r', encoding='utf-8') as fh:
                        content = fh.read()
                        if ('"' + t + '"' in content) or ("'" + t + "'" in content) or (t in content):
                            refs.append(os.path.relpath(filepath, src_dir))
                except:
                    pass
    if refs:
        ref_unique = sorted(set(refs))[:10]
        if len(ref_unique) > 5:
            print(f"  {t}: FOUND in {len(ref_unique)} files (showing 5): {ref_unique[:5]}")
        else:
            print(f"  {t}: FOUND in {ref_unique}")
    else:
        print(f"  {t}: NOT FOUND in any src file")
