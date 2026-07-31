#!/usr/bin/env python3
"""E2E chain verification"""
import sqlite3, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DB_DIR = r'C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global'

FRONTEND_COUNTRY_DB_MAP = {
    'brazil': 'brazil', 'argentina': 'argentina', 'uruguay': 'uruguay',
    'usa': 'usa', 'canada': 'canada', 'australia': 'australia',
    'new_zealand': 'new_zealand', 'europe': 'europe',
    'mexico': 'mexico', 'paraguay': 'paraguay', 'japan': 'japan',
    'korea': 'korea', 'south_africa': 'south_africa', 'uk': 'uk',
}

BACKEND_DB_PATHS = {
    'argentina': 'cattle_argentina.db', 'brazil': 'cattle_brazil.db',
    'usa': 'cattle_usa.db', 'australia': 'cattle_australia.db',
    'canada': 'cattle_canada.db', 'europe': 'cattle_europe.db',
    'new_zealand': 'cattle_new_zealand.db', 'uruguay': 'cattle_uruguay.db',
    'climate': 'cattle_climate.db', 'comtrade': 'cattle_comtrade.db',
    'fao': 'cattle_fao.db', 'mla': 'cattle_mla.db',
    'mars': 'cattle_usa.db', 'grain_futures': 'cattle_climate.db',
    'pasture_weather': 'cattle_climate.db', 'pasture_pdsi': 'cattle_climate.db',
    'pasture_spei': 'cattle_climate.db', 'pasture_ndvi': 'cattle_climate.db',
    'ers_feed_grains': 'cattle_usa.db', 'ers_livestock_outlook': 'cattle_usa.db',
    'nass_cattle_inventory': 'cattle_usa.db', 'us_drought': 'cattle_usa.db',
    'cold_storage': 'cattle_usa.db', 'cftc_cot': 'cattle_usa.db',
    'nass_pasture_crop': 'cattle_usa.db', 'nass_pasture_condition': 'cattle_usa.db',
    'oecd': 'cattle_global.db', 'wasde': 'cattle_climate.db',
    'gee_ndvi': 'cattle_climate.db', 'grace': 'cattle_climate.db',
    'pasture_weather_125': 'cattle_climate.db', 'agridata': 'cattle_europe.db',
    'ams_lmr': 'cattle_usa.db', 'wb_pink_sheet': 'cattle_climate.db',
    'imf_weo': 'cattle_global.db', 'fas_gats': 'cattle_usa.db',
    'fas_psd': 'cattle_global.db', 'mexico': 'cattle_mexico.db',
    'paraguay': 'cattle_paraguay.db', 'japan': 'cattle_japan.db',
    'japan_estat': 'cattle_japan.db', 'korea': 'cattle_korea.db',
    'south_africa': 'cattle_south_africa.db', 'uk': 'cattle_uk.db',
}

# CATTLE_GLOBAL_CARDS targetDb values (from frontend)
CARDS_TARGET_DB = {
    'europe': 'cattle_europe.db', 'canada': 'cattle_canada.db',
    'new_zealand': 'cattle_new_zealand.db', 'comtrade': 'cattle_comtrade.db',
    'australia': 'cattle_australia.db', 'argentina': 'cattle_argentina.db',
    'climate': 'cattle_climate.db', 'drought': 'cattle_climate.db',
    'spei': 'cattle_climate.db', 'agro_climate': 'cattle_climate.db',
    'state_climate': 'cattle_climate.db', 'fao': 'cattle_fao.db',
    'nass': 'cattle_usa.db', 'usda_psd': 'global_psd.db',
    'mars': 'cattle_usa.db', 'cold_storage': 'cattle_usa.db',
    'us_drought': 'cattle_usa.db', 'ers_feed_grains': 'cattle_usa.db',
    'ers_livestock_outlook': 'cattle_usa.db', 'nass_cattle_inventory': 'cattle_usa.db',
    'oecd': 'cattle_global.db', 'gee_ndvi': 'cattle_climate.db',
    'grace': 'cattle_climate.db', 'wasde': 'cattle_climate.db',
    'uk': 'cattle_global.db',  # Card says cattle_global.db
    'cftc_cot': 'cattle_usa.db', 'grain_futures': 'cattle_climate.db',
    'nass_pasture_crop': 'cattle_usa.db', 'pasture_weather': 'cattle_climate.db',
    'pasture_weather_125': 'cattle_climate.db', 'pasture_ndvi': 'cattle_climate.db',
    'pasture_pdsi': 'cattle_climate.db', 'pasture_spei': 'cattle_climate.db',
    'agridata': 'cattle_europe.db', 'usa': 'cattle_usa.db',
    'brazil': 'cattle_brazil.db', 'uruguay': 'cattle_uruguay.db',
    'mexico': 'cattle_global.db',  # Card says cattle_global.db
    'paraguay': 'cattle_global.db',  # Card says cattle_global.db
    'japan': 'cattle_global.db',  # Card says cattle_global.db
    'japan_estat': 'cattle_japan.db', 'korea': 'cattle_global.db',
    'south_africa': 'cattle_global.db',
    'ams_lmr': 'cattle_usa.db', 'wb_pink_sheet': 'cattle_global.db',
    'imf_weo': 'cattle_global.db', 'fas_gats': 'cattle_global.db',
    'fas_psd': 'cattle_global.db', 'mla': 'cattle_australia.db',
    'nass_pasture_condition': 'cattle_usa.db',
}

print('=' * 80)
print('E2E CHAIN: CATTLE_GLOBAL_CARDS.targetDb vs BACKEND DB_PATHS')
print('=' * 80)

mismatches = []
for source, card_db in sorted(CARDS_TARGET_DB.items()):
    backend_db = BACKEND_DB_PATHS.get(source, 'NOT_FOUND')
    if card_db != backend_db:
        mismatches.append((source, card_db, backend_db))
        print(f'  [MISMATCH] {source}: card={card_db} vs backend={backend_db}')
    else:
        print(f'  [OK] {source}: {card_db}')

print(f'\nTotal mismatches: {len(mismatches)}')

# Check DB file existence
print('\n' + '=' * 80)
print('DATABASE FILE EXISTENCE')
print('=' * 80)
all_dbs = set(BACKEND_DB_PATHS.values()) | set(CARDS_TARGET_DB.values()) | {'cattle_global.db'}
for db_file in sorted(all_dbs):
    db_path = os.path.join(DB_DIR, db_file)
    exists = os.path.exists(db_path)
    size = os.path.getsize(db_path) if exists else 0
    status = f'{size:,} bytes' if exists else 'NOT FOUND'
    print(f'  {db_file}: {status}')

# Frontend COUNTRY_DB_MAP resolution
print('\n' + '=' * 80)
print('FRONTEND COUNTRY_DB_MAP -> BACKEND RESOLUTION')
print('=' * 80)
for country, frontend_source in sorted(FRONTEND_COUNTRY_DB_MAP.items()):
    backend_db = BACKEND_DB_PATHS.get(frontend_source, 'NOT_FOUND')
    db_path = os.path.join(DB_DIR, backend_db)
    exists = os.path.exists(db_path)
    status = 'OK' if exists else 'MISSING'
    print(f'  [{status}] {country}: getSourceTables("{frontend_source}") -> {backend_db}')

# cattle_global.db contents
print('\n' + '=' * 80)
print('cattle_global.db TABLES')
print('=' * 80)
global_db_path = os.path.join(DB_DIR, 'cattle_global.db')
if os.path.exists(global_db_path):
    conn = sqlite3.connect(global_db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = cur.fetchall()
    print(f'  Total tables: {len(tables)}')
    for t in tables:
        cur.execute(f'SELECT COUNT(*) FROM "{t[0]}"')
        cnt = cur.fetchone()[0]
        print(f'    {t[0]}: {cnt} rows')
    conn.close()

# Check individual country DBs for mexico/paraguay/japan/korea/south_africa/uk
# These have COUNTRY_DB_MAP entries but CATTLE_GLOBAL_CARDS says cattle_global.db
print('\n' + '=' * 80)
print('COUNTRY DB CHECK: mexico/paraguay/japan/korea/south_africa/uk')
print('=' * 80)
for country in ['mexico', 'paraguay', 'japan', 'korea', 'south_africa', 'uk']:
    db_file = f'cattle_{country}.db'
    db_path = os.path.join(DB_DIR, db_file)
    exists = os.path.exists(db_path)
    if exists:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = cur.fetchall()
        total_rows = 0
        for t in tables:
            cur.execute(f'SELECT COUNT(*) FROM "{t[0]}"')
            cnt = cur.fetchone()[0]
            total_rows += cnt
        conn.close()
        print(f'  {db_file}: {len(tables)} tables, {total_rows} total rows')
        for t in tables:
            cur2 = sqlite3.connect(db_path).execute(f'SELECT COUNT(*) FROM "{t[0]}"')
            cnt = cur2.fetchone()[0]
            print(f'    {t[0]}: {cnt} rows')
    else:
        print(f'  {db_file}: NOT FOUND')
