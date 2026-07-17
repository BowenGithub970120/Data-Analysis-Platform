import sqlite3
from collections import Counter, defaultdict


def get_cols(src, t):
    try:
        con = sqlite3.connect(f'data/cattle_global/cattle_{src}.db')
        c = con.cursor()
        cols = [r[1] for r in c.execute(f'PRAGMA table_info("{t}")').fetchall()]
        n = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        con.close()
        return cols, n
    except Exception: return [], 0

UPSTREAM = ['feed','grain','corn','soy','meal','crop','acreage','climate','weather',
            'temperature','gistemp','oni','soi','nao','iod','pdo','mei','mjo','aao',
            'sst','enso','olr','qbo','teleconn','pacific','nino','madden','whwp',
            'precip','tna','tsa','npi','tni','pac','atl','ea_wr','forecast','weekly_slaughter',
            'precio','gancho','pie','price','retail','wholesale','consumer','futures',
            'export','import','trade','destino','mercado','producto','cpi','ipcva']
MIDSTREAM = ['inventory','stocks','herd','cattle','bovin','faena','slaughter','cow','heifer',
             'steer','bull','novill','beef','production','breed','inshipment','calf_crop',
             'operaciones','rubro','peso','carne_pais','carne_rubro','lacteos',
             'gdp','consumo','capita','interno','industry','consum','market','abate','abqu','abpe',
             'carcass','weight','feeding','calf']
DOWNSTREAM = ['price','precio','export','import','trade','commerc','destino','mercado',
              'gancho','pie','bgi_futures','futures','contract','cepea','b3_','ipcva_',
              'consumer_prices','comtrade','fao','retail','wholesale','capita',
              'ipcva_precios_gancho','ipcva_precios_pie','ipcva_consumer_prices',
              'consumer_prices','industry_indicators','magyp_mercosur_price',
              'mercosur_price','international_price']

CLIMATE_TABLES = {'oni','soi','nao','iod','pdo','mei','mjo_vp200','ao_aao','atl_sst','ea_wr',
                  'nasa_gistemp','nino_sst','olr','qbo','teleconn','tna_tsa','tni','whwp',
                  'pac_warmpool','nino_weekly'}

def classify(src, t, cols):
    if t in CLIMATE_TABLES:
        return 'upstream'
    # SENASA 出口（按目的地）
    if 'senasa' in t and 'pais' in t:
        return 'downstream'
    # SENASA 国内生产
    if t.startswith('senasa_carne_rubro') or t.startswith('senasa_crns') or t.startswith('senasa_lacteos'):
        return 'midstream'
    # 屠宰类（中游）
    if any(k in t for k in ['faena','slaughter','abate','abqu','abpe']):
        return 'midstream'
    # 存栏类（中游）
    if any(k in t for k in ['inventory','stocks','herd','livestock','cattle_supply',
                             'cattle_calf_crop','cattle_cows','cattle_heifers',
                             'cattle_inshipments','cattle_marketings','cattle_operations',
                             'cattle_steers','cattle_feeding','feeder_supply',
                             'heifers_herd','meat_supply','meat_stats','meat_prod']):
        return 'midstream'
    # 出口类（下游）
    if any(k in t for k in ['export','destino','mercado','exportador','producto',
                             'comtrade']):
        return 'downstream'
    # 价格类（下游）
    if any(k in t for k in ['price','precio','gancho','pie','bgi_futures',
                             'cepea','ipcva_precios','ipcva_consumer','ipcva_avg_weights',
                             'b3_bgi','fao_prices','wholesale_prices','livestock_prices',
                             'industry_indicators']):
        return 'downstream'
    # 屠宰/存栏权重
    if any(k in t for k in ['cattle_value','cattle_value_per_head']):
        return 'midstream'
    # 行业指标
    if 'indicators' in t or 'industry' in t or 'monthly_summary' in t:
        return 'midstream'
    # 生产
    if 'production' in t and 'meat' not in t:
        return 'midstream'
    if 'meat_prod' in t:
        return 'midstream'
    # 乳制品
    if 'milk' in t:
        return 'midstream'
    # 作物面积/猪/羊/温室
    if any(k in t for k in ['crop_acreage','hog','sheep','greenhouse','seed_crush']):
        return 'upstream'
    # 杂项
    return 'midstream'

# 全部表
SOURCES = {
  'brazil': ['cepea_precos','b3_bgi_futures','ipea_abate12_abqubo12','ipea_abate12_abqubv12','ipea_abate12_abquva12','ipea_abate12_abquno12','ipea_abate12_abpebo12','ipea_abate12_abpebv12','ipea_abate12_abpeva12','ipea_abate12_abpeno12','ipea_deral12_prbgo12','ipea_ifs12_beefb12','ibge_slaughter_monthly','ibge_slaughter_state'],
  'argentina': ['magyp_cattle_price','magyp_cattle_slaughter','magyp_cattle_indicators','magyp_industry_indicators','magyp_mercosur_price','magyp_international_price','magyp_monthly_summary','mercosur_price','monthly_summary','senasa_carne_pais','senasa_carne_rubro_mes','senasa_crns_operaci_n_por_especie','senasa_crns_pais_por_operaci_n','senasa_lacteos_pais','ipcva_avg_weights','ipcva_consumer_prices','ipcva_precios_gancho','ipcva_precios_pie','ipcva_production','international_price'],
  'uruguay': ['inac_precios','inac_faena_bovinos_mensual','inac_faena_edad','inac_faena_especie','inac_faena_establecimiento','inac_faena_establecimiento_mes','inac_faena_peso_categoria','inac_faena_peso_especie','inac_precios_meta','inac_exportacion_destino','inac_exportacion_evolucion','inac_exportacion_mercados','inac_exportacion_exportador','inac_exportacion_producto','inac_monthly_slaughter_serie_faena','inac_monthly_slaughter_tabla_din_mica_1','inac_monthly_slaughter_tabla_din_mica_2','inac_monthly_weights_bovinos','inac_monthly_weights_tabla_din_mica','inac_weekly_slaughter_bovinos','inac_weekly_slaughter_ovinos','inac_weekly_dressing_dcp3_bdd','inac_weekly_dressing_grafico','inac_annual_slaughter_faenaxdpto_1991_al_2000','inac_annual_slaughter_faenaxdpto_2001','inac_annual_slaughter_faenaxdpto_2002_en_adelante','inac_annual_slaughter_tabla_din_mica_1','inac_annual_slaughter_tabla_din_mica_2'],
  'usa': ['usda_livestock_prices','usda_meat_supply','nass_cattle_data','usda_cattle_feeding','usda_cattle_inventory','usda_cattle_all_inventory','usda_cattle_calf_crop','usda_cattle_cows','usda_cattle_heifers','usda_cattle_inshipments','usda_cattle_marketings','usda_cattle_operations','usda_cattle_steers','usda_dairy_annual','usda_dairy_cows_state','usda_dairy_milk_prod','usda_dairy_milk_supply','usda_dairy_product_supply','usda_dairy_situation','usda_feeder_supply','usda_heifers_herd','usda_livestock_slaughter','usda_meat_stats','usda_slaughter_avg_dressed_weight','usda_slaughter_avg_live_weight','usda_slaughter_calves_commercial','usda_slaughter_cattle_commercial','usda_slaughter_cattle_fi','usda_slaughter_hogs_fi','usda_slaughter_pct_change','usda_slaughter_red_meat_comm','usda_slaughter_red_meat_prod','usda_slaughter_red_meat_prod_state','usda_slaughter_sheep_fi','usda_weekly_meat_production','usda_wholesale_prices'],
  'australia': ['aus_export_price_idx','aus_slaughter_v2','aus_meat_prod_v2'],
  'canada': ['statcan_livestock_value_per_head','statcan_cattle_supply_disp','statcan_cattle_inventory','statcan_farm_product_prices','statcan_crop_acreage','statcan_greenhouse_ops','statcan_greenhouse_plants','statcan_hog_carcass_grades','statcan_hog_stats','statcan_seed_crush','statcan_sheep_supply_disp'],
  'new_zealand': ['nz_livestock','nz_weekly_slaughter'],
  'europe': ['euro_meat_prod','euro_slaughter','euro_milk'],
  'climate': ['nasa_gistemp','oni','soi','ao_aao','atl_sst','ea_wr','iod','mei','mjo_vp200','nao','nino_sst','nino_weekly','olr','pac_warmpool','pdo','qbo','teleconn','tna_tsa','tni','whwp'],
  'comtrade': ['comtrade_trade'],
  'fao': ['fao_prices'],
}

stats = Counter()
buckets = defaultdict(list)
for src, tables in SOURCES.items():
    for t in tables:
        cols, n = get_cols(src, t)
        if not cols: continue
        cat = classify(src, t, cols)
        stats[cat] += 1
        buckets[cat].append(f'{src}.{t} ({n}r)')

print('=== 产业链分类统计 ===\n')
for cat in ['upstream','midstream','downstream']:
    label = {'upstream':'上游（饲料/原料/气候）','midstream':'中游（养殖/存栏/屠宰）','downstream':'下游（加工/价格/进出口）'}[cat]
    print(f'--- {label}: {stats[cat]} 张表 ---\n')
    for x in buckets[cat]:
        print(f'  {x}')
    print()
