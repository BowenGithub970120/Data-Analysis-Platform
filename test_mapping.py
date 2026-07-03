import urllib.request
import json
import re

# Replicate frontend normalizePartName logic
def squash_key(raw):
    return re.sub(r'\s+', '', raw).lower()

# Build mapping index from the file
# Read the PART_NAME_MAP from usePartNameMap.ts
map_entries = []
with open('src/views/market-analysis/macro-analysis/composables/usePartNameMap.ts', 'r', encoding='utf-8') as f:
    content = f.read()

# Find all ['...', '...'] entries
pattern = re.findall(r"\['(.+?)'\s*,\s*'(.+?)'\]", content)
for raw, std in pattern:
    map_entries.append((raw, std))

# Build index
index = {}
for raw, std in map_entries:
    key = squash_key(raw)
    if key not in index:
        index[key] = std

print(f"Loaded {len(index)} unique mapping entries")

# Fetch distinct product names from API
resp = urllib.request.urlopen('http://127.0.0.1:8002/api/v1/market-data/prices/distinct-all')
data = json.loads(resp.read().decode('utf-8'))
names = data.get('product_name', [])
print(f"\nTotal distinct product_names in DB: {len(names)}")

# Test normalization
unmapped = []
mapped_count = 0
norm_results = {}
for name in names:
    trimmed = name.strip() if name else ''
    if not trimmed:
        continue
    key = squash_key(trimmed)
    if key in index:
        mapped_count += 1
        std = index[key]
        if std not in norm_results:
            norm_results[std] = []
        norm_results[std].append(name)
    else:
        unmapped.append(name)

print(f"Mapped: {mapped_count}/{len(names)} ({100*mapped_count/len(names):.1f}%)")
print(f"Unique standard names: {len(norm_results)}")
print(f"\nUnmapped names ({len(unmapped)}):")
for u in unmapped[:20]:
    print(f"  [{u}]")

print(f"\nSample mappings (first 10):")
for i, (std, raws) in enumerate(list(norm_results.items())[:10]):
    print(f"  {std} <- {raws[:3]}")

# Check supply_type
supply_types = data.get('supply_type', [])
print(f"\nSupply types in DB: {supply_types}")
