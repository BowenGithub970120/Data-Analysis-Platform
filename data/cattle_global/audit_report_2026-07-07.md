# Cattle Global 数据源全量审计报告

**审计日期**: 2026-07-07 10:54
**审计范围**: 12 个源数据库

## 1. 健康度汇总

| DB 文件 | 健康度 | 表数量 | 总行数 | 问题数 | P0 | P1 | P2 | P3 |
|---------|--------|--------|--------|--------|----|----|----|----|
| cattle_argentina.db | **D** | 20 | 5,222 | 10 | 0 | 3 | 7 | 0 |
| cattle_australia.db | **B** | 3 | 67,553 | 3 | 0 | 0 | 3 | 0 |
| cattle_brazil.db | **B** | 14 | 70,783 | 1 | 0 | 0 | 1 | 0 |
| cattle_canada.db | **C** | 11 | 80,295 | 55 | 0 | 0 | 55 | 0 |
| cattle_climate.db | **A** | 20 | 20,948 | 0 | 0 | 0 | 0 | 0 |
| cattle_comtrade.db | **A** | 1 | 7,571 | 0 | 0 | 0 | 0 | 0 |
| cattle_europe.db | **A** | 3 | 311,123 | 0 | 0 | 0 | 0 | 0 |
| cattle_fao.db | **A** | 5 | 76,090 | 0 | 0 | 0 | 0 | 0 |
| cattle_mla.db | **B** | 12 | 8,417,860 | 1 | 0 | 0 | 1 | 0 |
| cattle_new_zealand.db | **B** | 2 | 20,102 | 1 | 0 | 0 | 1 | 0 |
| cattle_uruguay.db | **D** | 28 | 84,231 | 55 | 0 | 8 | 47 | 0 |
| cattle_usa.db | **C** | 36 | 576,566 | 25 | 0 | 0 | 25 | 0 |
| **合计** | — | — | **9,738,344** | **151** | — | — | — | — |

### 评分标准
- **A**: 无问题或仅有轻微问题 (P3)
- **B**: 有少量中等问题 (P2)
- **C**: 有较多中等问题或少量重要问题 (P1)
- **D**: 有多个重要问题 (P1 ≥ 3)
- **F**: 有严重问题 (P0)

## 2. 各 DB 详细审计结果

### cattle_argentina.db — 健康度: D

- **总表数**: 20
- **总行数**: 5,222

#### 表清单

| 表名 | 行数 |
|------|------|
| international_price | 132 |
| ipcva_avg_weights | 311 |
| ipcva_consumer_prices | 290 |
| ipcva_precios_gancho | 1,116 |
| ipcva_precios_pie | 1,116 |
| ipcva_production | 311 |
| magyp_cattle_indicators | 437 |
| magyp_cattle_price | 89 |
| magyp_cattle_slaughter | 86 |
| magyp_industry_indicators | 437 |
| magyp_international_price | 132 |
| magyp_mercosur_price | 132 |
| magyp_monthly_summary | 125 |
| mercosur_price | 132 |
| monthly_summary | 126 |
| senasa_carne_pais | 20 |
| senasa_carne_rubro_mes | 12 |
| senasa_crns_operaci_n_por_especie | 98 |
| senasa_crns_pais_por_operaci_n | 98 |
| senasa_lacteos_pais | 22 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P1 | senasa_carne_rubro_mes | Table uses 12 generic column names (col_X) — column mapping needed |
| P1 | senasa_crns_operaci_n_por_especie | Table uses 8 generic column names (col_X) — column mapping needed |
| P1 | senasa_crns_pais_por_operaci_n | Table uses 8 generic column names (col_X) — column mapping needed |
| P2 | senasa_crns_operaci_n_por_especie | Column 'operaci_n_por_especie' has 96% NULL/empty values (94/98) |
| P2 | senasa_crns_operaci_n_por_especie | Column 'col_1' has 99% NULL/empty values (97/98) |
| P2 | senasa_crns_operaci_n_por_especie | Column 'col_2' has 99% NULL/empty values (97/98) |
| P2 | senasa_crns_operaci_n_por_especie | Column 'col_3' has 92% NULL/empty values (90/98) |
| P2 | senasa_crns_pais_por_operaci_n | Column 'pais_por_operaci_n' has 96% NULL/empty values (94/98) |
| P2 | senasa_crns_pais_por_operaci_n | Column 'col_1' has 96% NULL/empty values (94/98) |
| P2 | senasa_crns_pais_por_operaci_n | Column 'col_2' has 93% NULL/empty values (91/98) |

### cattle_australia.db — 健康度: B

- **总表数**: 3
- **总行数**: 67,553

#### 表清单

| 表名 | 行数 |
|------|------|
| aus_export_price_idx | 1,748 |
| aus_meat_prod_v2 | 30,778 |
| aus_slaughter_v2 | 35,027 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P2 | aus_slaughter_v2 | Column 'unit' has 100% NULL/empty values (35027/35027) |
| P2 | aus_meat_prod_v2 | Column 'unit' has 100% NULL/empty values (30778/30778) |
| P2 | aus_export_price_idx | Column 'unit' has 100% NULL/empty values (1748/1748) |

### cattle_brazil.db — 健康度: B

- **总表数**: 14
- **总行数**: 70,783

#### 表清单

| 表名 | 行数 |
|------|------|
| b3_bgi_futures | 11,453 |
| cepea_precos | 35,500 |
| ibge_slaughter_monthly | 702 |
| ibge_slaughter_state | 17,466 |
| ipea_abate12_abpebo12 | 615 |
| ipea_abate12_abpebv12 | 615 |
| ipea_abate12_abpeno12 | 351 |
| ipea_abate12_abpeva12 | 615 |
| ipea_abate12_abqubo12 | 615 |
| ipea_abate12_abqubv12 | 615 |
| ipea_abate12_abquno12 | 351 |
| ipea_abate12_abquva12 | 615 |
| ipea_deral12_prbgo12 | 437 |
| ipea_ifs12_beefb12 | 833 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P2 | cepea_precos | Column 'brl_cabeca' has 100% NULL/empty values (35500/35500) |

### cattle_canada.db — 健康度: C

- **总表数**: 11
- **总行数**: 80,295

#### 表清单

| 表名 | 行数 |
|------|------|
| statcan_cattle_inventory | 23,645 |
| statcan_cattle_supply_disp | 1,456 |
| statcan_crop_acreage | 4,041 |
| statcan_farm_product_prices | 30,961 |
| statcan_greenhouse_ops | 2,280 |
| statcan_greenhouse_plants | 10,901 |
| statcan_hog_carcass_grades | 333 |
| statcan_hog_stats | 5,291 |
| statcan_livestock_value_per_head | 880 |
| statcan_seed_crush | 108 |
| statcan_sheep_supply_disp | 399 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P2 | statcan_greenhouse_ops | Column 'DGUID' has 100% NULL/empty values (2280/2280) |
| P2 | statcan_greenhouse_ops | Column 'STATUS' has 100% NULL/empty values (2280/2280) |
| P2 | statcan_greenhouse_ops | Column 'SYMBOL' has 100% NULL/empty values (2280/2280) |
| P2 | statcan_greenhouse_ops | Column 'TERMINATED' has 100% NULL/empty values (2280/2280) |
| P2 | statcan_greenhouse_ops | Column 'DECIMALS' has 100% NULL/empty values (2280/2280) |
| P2 | statcan_greenhouse_plants | Column 'DGUID' has 100% NULL/empty values (10901/10901) |
| P2 | statcan_greenhouse_plants | Column 'STATUS' has 100% NULL/empty values (10901/10901) |
| P2 | statcan_greenhouse_plants | Column 'SYMBOL' has 100% NULL/empty values (10901/10901) |
| P2 | statcan_greenhouse_plants | Column 'TERMINATED' has 100% NULL/empty values (10901/10901) |
| P2 | statcan_greenhouse_plants | Column 'DECIMALS' has 100% NULL/empty values (10901/10901) |
| P2 | statcan_crop_acreage | Column 'DGUID' has 100% NULL/empty values (4041/4041) |
| P2 | statcan_crop_acreage | Column 'STATUS' has 100% NULL/empty values (4041/4041) |
| P2 | statcan_crop_acreage | Column 'SYMBOL' has 100% NULL/empty values (4041/4041) |
| P2 | statcan_crop_acreage | Column 'TERMINATED' has 100% NULL/empty values (4041/4041) |
| P2 | statcan_crop_acreage | Column 'DECIMALS' has 100% NULL/empty values (4041/4041) |
| P2 | statcan_seed_crush | Column 'DGUID' has 100% NULL/empty values (108/108) |
| P2 | statcan_seed_crush | Column 'STATUS' has 100% NULL/empty values (108/108) |
| P2 | statcan_seed_crush | Column 'SYMBOL' has 100% NULL/empty values (108/108) |
| P2 | statcan_seed_crush | Column 'TERMINATED' has 100% NULL/empty values (108/108) |
| P2 | statcan_seed_crush | Column 'DECIMALS' has 100% NULL/empty values (108/108) |
| P2 | statcan_cattle_inventory | Column 'DGUID' has 100% NULL/empty values (23645/23645) |
| P2 | statcan_cattle_inventory | Column 'STATUS' has 100% NULL/empty values (23645/23645) |
| P2 | statcan_cattle_inventory | Column 'SYMBOL' has 100% NULL/empty values (23645/23645) |
| P2 | statcan_cattle_inventory | Column 'TERMINATED' has 100% NULL/empty values (23645/23645) |
| P2 | statcan_cattle_inventory | Column 'DECIMALS' has 100% NULL/empty values (23645/23645) |
| P2 | statcan_cattle_supply_disp | Column 'DGUID' has 100% NULL/empty values (1456/1456) |
| P2 | statcan_cattle_supply_disp | Column 'STATUS' has 100% NULL/empty values (1456/1456) |
| P2 | statcan_cattle_supply_disp | Column 'SYMBOL' has 100% NULL/empty values (1456/1456) |
| P2 | statcan_cattle_supply_disp | Column 'TERMINATED' has 100% NULL/empty values (1456/1456) |
| P2 | statcan_cattle_supply_disp | Column 'DECIMALS' has 100% NULL/empty values (1456/1456) |
| P2 | statcan_livestock_value_per_head | Column 'DGUID' has 100% NULL/empty values (880/880) |
| P2 | statcan_livestock_value_per_head | Column 'STATUS' has 100% NULL/empty values (880/880) |
| P2 | statcan_livestock_value_per_head | Column 'SYMBOL' has 100% NULL/empty values (880/880) |
| P2 | statcan_livestock_value_per_head | Column 'TERMINATED' has 100% NULL/empty values (880/880) |
| P2 | statcan_livestock_value_per_head | Column 'DECIMALS' has 100% NULL/empty values (880/880) |
| P2 | statcan_hog_carcass_grades | Column 'DGUID' has 100% NULL/empty values (333/333) |
| P2 | statcan_hog_carcass_grades | Column 'STATUS' has 100% NULL/empty values (333/333) |
| P2 | statcan_hog_carcass_grades | Column 'SYMBOL' has 100% NULL/empty values (333/333) |
| P2 | statcan_hog_carcass_grades | Column 'TERMINATED' has 100% NULL/empty values (333/333) |
| P2 | statcan_hog_carcass_grades | Column 'DECIMALS' has 100% NULL/empty values (333/333) |
| P2 | statcan_sheep_supply_disp | Column 'DGUID' has 100% NULL/empty values (399/399) |
| P2 | statcan_sheep_supply_disp | Column 'STATUS' has 100% NULL/empty values (399/399) |
| P2 | statcan_sheep_supply_disp | Column 'SYMBOL' has 100% NULL/empty values (399/399) |
| P2 | statcan_sheep_supply_disp | Column 'TERMINATED' has 100% NULL/empty values (399/399) |
| P2 | statcan_sheep_supply_disp | Column 'DECIMALS' has 100% NULL/empty values (399/399) |
| P2 | statcan_hog_stats | Column 'DGUID' has 100% NULL/empty values (5291/5291) |
| P2 | statcan_hog_stats | Column 'STATUS' has 100% NULL/empty values (5291/5291) |
| P2 | statcan_hog_stats | Column 'SYMBOL' has 100% NULL/empty values (5291/5291) |
| P2 | statcan_hog_stats | Column 'TERMINATED' has 100% NULL/empty values (5291/5291) |
| P2 | statcan_hog_stats | Column 'DECIMALS' has 100% NULL/empty values (5291/5291) |
| P2 | statcan_farm_product_prices | Column 'DGUID' has 100% NULL/empty values (30961/30961) |
| P2 | statcan_farm_product_prices | Column 'STATUS' has 100% NULL/empty values (30961/30961) |
| P2 | statcan_farm_product_prices | Column 'SYMBOL' has 100% NULL/empty values (30961/30961) |
| P2 | statcan_farm_product_prices | Column 'TERMINATED' has 100% NULL/empty values (30961/30961) |
| P2 | statcan_farm_product_prices | Column 'DECIMALS' has 100% NULL/empty values (30961/30961) |

### cattle_climate.db — 健康度: A

- **总表数**: 20
- **总行数**: 20,948

#### 表清单

| 表名 | 行数 |
|------|------|
| ao_aao | 924 |
| atl_sst | 534 |
| ea_wr | 948 |
| iod | 1,864 |
| mei | 569 |
| mjo_vp200 | 3,538 |
| nao | 948 |
| nasa_gistemp | 147 |
| nino_sst | 534 |
| nino_weekly | 2,340 |
| olr | 609 |
| oni | 917 |
| pac_warmpool | 930 |
| pdo | 936 |
| qbo | 564 |
| soi | 906 |
| teleconn | 918 |
| tna_tsa | 940 |
| tni | 934 |
| whwp | 948 |

✅ 未发现问题

### cattle_comtrade.db — 健康度: A

- **总表数**: 1
- **总行数**: 7,571

#### 表清单

| 表名 | 行数 |
|------|------|
| comtrade_trade | 7,571 |

✅ 未发现问题

### cattle_europe.db — 健康度: A

- **总表数**: 3
- **总行数**: 311,123

#### 表清单

| 表名 | 行数 |
|------|------|
| euro_meat_prod | 257,217 |
| euro_milk | 9,418 |
| euro_slaughter | 44,488 |

✅ 未发现问题

### cattle_fao.db — 健康度: A

- **总表数**: 5
- **总行数**: 76,090

#### 表清单

| 表名 | 行数 |
|------|------|
| fao_prices | 75,509 |
| fao_production_crops_livestock_e_areacodes | 244 |
| fao_production_crops_livestock_e_elements | 20 |
| fao_production_crops_livestock_e_flags | 5 |
| fao_production_crops_livestock_e_itemcodes | 312 |

✅ 未发现问题

### cattle_mla.db — 健康度: B

- **总表数**: 12
- **总行数**: 8,417,860

#### 表清单

| 表名 | 行数 |
|------|------|
| mla_indicators | 19 |
| mla_report10_nlrs_slaughter | 7,814 |
| mla_report1_exports | 1,507 |
| mla_report3_slaughter_prod | 5,730 |
| mla_report4_yardings | 45,247 |
| mla_report5_indicators_by_indicator | 71,375 |
| mla_report6_indicators_by_saleyard | 8,266,409 |
| mla_report7_global_cattle | 9,399 |
| mla_report8_us_domestic | 3,562 |
| mla_report9_us_import | 6,678 |
| mla_reports_index | 13 |
| mla_saleyards | 107 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P2 | mla_report4_yardings | Column 'report_date' has 100% NULL/empty values (45247/45247) |

### cattle_new_zealand.db — 健康度: B

- **总表数**: 2
- **总行数**: 20,102

#### 表清单

| 表名 | 行数 |
|------|------|
| nz_livestock | 19,626 |
| nz_weekly_slaughter | 476 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P2 | nz_livestock | Column 'unit' has 100% NULL/empty values (19626/19626) |

### cattle_uruguay.db — 健康度: D

- **总表数**: 28
- **总行数**: 84,231

#### 表清单

| 表名 | 行数 |
|------|------|
| inac_annual_slaughter_faenaxdpto_1991_al_2000 | 763 |
| inac_annual_slaughter_faenaxdpto_2001 | 174 |
| inac_annual_slaughter_faenaxdpto_2002_en_adelante | 4,104 |
| inac_annual_slaughter_tabla_din_mica_1 | 75 |
| inac_annual_slaughter_tabla_din_mica_2 | 50 |
| inac_exportacion_destino | 6,603 |
| inac_exportacion_evolucion | 24 |
| inac_exportacion_exportador | 8,077 |
| inac_exportacion_mercados | 3,247 |
| inac_exportacion_producto | 524 |
| inac_faena_bovinos_mensual | 185 |
| inac_faena_edad | 140 |
| inac_faena_especie | 925 |
| inac_faena_establecimiento | 5,939 |
| inac_faena_establecimiento_mes | 5,422 |
| inac_faena_peso_categoria | 740 |
| inac_faena_peso_especie | 185 |
| inac_monthly_slaughter_serie_faena | 8,347 |
| inac_monthly_slaughter_tabla_din_mica_1 | 18 |
| inac_monthly_slaughter_tabla_din_mica_2 | 52 |
| inac_monthly_weights_bovinos | 2,982 |
| inac_monthly_weights_tabla_din_mica | 19 |
| inac_precios | 2,371 |
| inac_precios_meta | 1 |
| inac_weekly_dressing_dcp3_bdd | 30,946 |
| inac_weekly_dressing_grafico | 66 |
| inac_weekly_slaughter_bovinos | 1,126 |
| inac_weekly_slaughter_ovinos | 1,126 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P1 | inac_weekly_slaughter_bovinos | Table uses 18 generic column names (col_X) — column mapping needed |
| P1 | inac_weekly_slaughter_ovinos | Table uses 18 generic column names (col_X) — column mapping needed |
| P1 | inac_monthly_slaughter_tabla_din_mica_1 | Table uses 16 generic column names (col_X) — column mapping needed |
| P1 | inac_monthly_slaughter_tabla_din_mica_2 | Table uses 16 generic column names (col_X) — column mapping needed |
| P1 | inac_monthly_weights_bovinos | Table uses 1 generic column names (col_X) — column mapping needed |
| P1 | inac_monthly_weights_tabla_din_mica | Table uses 4 generic column names (col_X) — column mapping needed |
| P1 | inac_annual_slaughter_tabla_din_mica_1 | Table uses 25 generic column names (col_X) — column mapping needed |
| P1 | inac_annual_slaughter_tabla_din_mica_2 | Table uses 15 generic column names (col_X) — column mapping needed |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_8' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_9' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_10' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_11' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_12' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_13' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_14' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_15' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_16' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_17' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_18' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_19' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_20' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_21' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_22' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_23' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_24' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_bovinos | Column 'col_25' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_8' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_9' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_10' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_11' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_12' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_13' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_14' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_15' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_16' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_17' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_18' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_19' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_20' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_21' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_22' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_23' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_24' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_slaughter_ovinos | Column 'col_25' has 100% NULL/empty values (1126/1126) |
| P2 | inac_weekly_dressing_grafico | Column 'value_4' has 100% NULL/empty values (66/66) |
| P2 | inac_weekly_dressing_grafico | Column 'value_5' has 100% NULL/empty values (66/66) |
| P2 | inac_monthly_weights_bovinos | Column 'col_6' has 100% NULL/empty values (2972/2982) |
| P2 | inac_monthly_weights_bovinos | Column 'live_weight_kg' has 3 negative values |
| P2 | inac_monthly_weights_bovinos | Column 'hook_weight_kg' has 3 negative values |
| P2 | inac_exportacion_producto | Column 'n1' has 94% NULL/empty values (495/524) |
| P2 | inac_faena_bovinos_mensual | Column 'novillos_py' has 100% NULL/empty values (185/185) |
| P2 | inac_faena_bovinos_mensual | Column 'vacas_py' has 100% NULL/empty values (185/185) |
| P2 | inac_faena_bovinos_mensual | Column 'terneros_py' has 100% NULL/empty values (185/185) |
| P2 | inac_faena_bovinos_mensual | Column 'toros_py' has 100% NULL/empty values (185/185) |
| P2 | inac_faena_bovinos_mensual | Column 'total_py' has 100% NULL/empty values (185/185) |

### cattle_usa.db — 健康度: C

- **总表数**: 36
- **总行数**: 576,566

#### 表清单

| 表名 | 行数 |
|------|------|
| nass_cattle_data | 423,560 |
| usda_cattle_all_inventory | 21 |
| usda_cattle_calf_crop | 40 |
| usda_cattle_cows | 40 |
| usda_cattle_feeding | 260 |
| usda_cattle_heifers | 58 |
| usda_cattle_inshipments | 57 |
| usda_cattle_inventory | 339 |
| usda_cattle_marketings | 26 |
| usda_cattle_operations | 10 |
| usda_cattle_steers | 40 |
| usda_dairy_annual | 611 |
| usda_dairy_cows_state | 13,888 |
| usda_dairy_milk_prod | 705 |
| usda_dairy_milk_supply | 7,862 |
| usda_dairy_product_supply | 13,937 |
| usda_dairy_situation | 576 |
| usda_feeder_supply | 242 |
| usda_heifers_herd | 345 |
| usda_livestock_prices | 4,460 |
| usda_livestock_slaughter | 434 |
| usda_meat_stats | 73,554 |
| usda_meat_supply | 28,097 |
| usda_slaughter_avg_dressed_weight | 54 |
| usda_slaughter_avg_live_weight | 56 |
| usda_slaughter_calves_commercial | 12 |
| usda_slaughter_cattle_commercial | 12 |
| usda_slaughter_cattle_fi | 18 |
| usda_slaughter_hogs_fi | 55 |
| usda_slaughter_pct_change | 23 |
| usda_slaughter_red_meat_comm | 23 |
| usda_slaughter_red_meat_prod | 56 |
| usda_slaughter_red_meat_prod_state | 27 |
| usda_slaughter_sheep_fi | 54 |
| usda_weekly_meat_production | 1 |
| usda_wholesale_prices | 7,013 |

#### 发现的问题

| 严重程度 | 表名 | 问题描述 |
|----------|------|----------|
| P2 | usda_feeder_supply | Column 'amount' has 9 negative values |
| P2 | usda_heifers_herd | Column 'amount' has 8 negative values |
| P2 | usda_cattle_feeding | Column 'amount' has 7 negative values |
| P2 | nass_cattle_data | Column 'county_name' has 100% NULL/empty values (423560/423560) |
| P2 | nass_cattle_data | Column 'domaincat_desc' has 96% NULL/empty values (405128/423560) |
| P2 | usda_cattle_all_inventory | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_cattle_calf_crop | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_cattle_cows | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_cattle_heifers | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_cattle_inshipments | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_cattle_inventory | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_cattle_marketings | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_cattle_steers | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_avg_dressed_weight | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_avg_live_weight | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_calves_commercial | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_cattle_commercial | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_cattle_fi | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_hogs_fi | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_pct_change | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_red_meat_comm | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_red_meat_prod | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_red_meat_prod_state | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_slaughter_sheep_fi | Possible encoding issue: replacement character (\ufffd) found |
| P2 | usda_livestock_slaughter | Possible encoding issue: replacement character (\ufffd) found |

## 3. 全局问题汇总

| 严重程度 | DB | 表名 | 问题描述 |
|----------|----|------|----------|
| P1 | cattle_argentina.db | senasa_carne_rubro_mes | Table uses 12 generic column names (col_X) — column mapping needed |
| P1 | cattle_argentina.db | senasa_crns_operaci_n_por_especie | Table uses 8 generic column names (col_X) — column mapping needed |
| P1 | cattle_argentina.db | senasa_crns_pais_por_operaci_n | Table uses 8 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Table uses 18 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Table uses 18 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_monthly_slaughter_tabla_din_mica_1 | Table uses 16 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_monthly_slaughter_tabla_din_mica_2 | Table uses 16 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_monthly_weights_bovinos | Table uses 1 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_monthly_weights_tabla_din_mica | Table uses 4 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_annual_slaughter_tabla_din_mica_1 | Table uses 25 generic column names (col_X) — column mapping needed |
| P1 | cattle_uruguay.db | inac_annual_slaughter_tabla_din_mica_2 | Table uses 15 generic column names (col_X) — column mapping needed |
| P2 | cattle_argentina.db | senasa_crns_operaci_n_por_especie | Column 'operaci_n_por_especie' has 96% NULL/empty values (94/98) |
| P2 | cattle_argentina.db | senasa_crns_operaci_n_por_especie | Column 'col_1' has 99% NULL/empty values (97/98) |
| P2 | cattle_argentina.db | senasa_crns_operaci_n_por_especie | Column 'col_2' has 99% NULL/empty values (97/98) |
| P2 | cattle_argentina.db | senasa_crns_operaci_n_por_especie | Column 'col_3' has 92% NULL/empty values (90/98) |
| P2 | cattle_argentina.db | senasa_crns_pais_por_operaci_n | Column 'pais_por_operaci_n' has 96% NULL/empty values (94/98) |
| P2 | cattle_argentina.db | senasa_crns_pais_por_operaci_n | Column 'col_1' has 96% NULL/empty values (94/98) |
| P2 | cattle_argentina.db | senasa_crns_pais_por_operaci_n | Column 'col_2' has 93% NULL/empty values (91/98) |
| P2 | cattle_australia.db | aus_slaughter_v2 | Column 'unit' has 100% NULL/empty values (35027/35027) |
| P2 | cattle_australia.db | aus_meat_prod_v2 | Column 'unit' has 100% NULL/empty values (30778/30778) |
| P2 | cattle_australia.db | aus_export_price_idx | Column 'unit' has 100% NULL/empty values (1748/1748) |
| P2 | cattle_brazil.db | cepea_precos | Column 'brl_cabeca' has 100% NULL/empty values (35500/35500) |
| P2 | cattle_canada.db | statcan_greenhouse_ops | Column 'DGUID' has 100% NULL/empty values (2280/2280) |
| P2 | cattle_canada.db | statcan_greenhouse_ops | Column 'STATUS' has 100% NULL/empty values (2280/2280) |
| P2 | cattle_canada.db | statcan_greenhouse_ops | Column 'SYMBOL' has 100% NULL/empty values (2280/2280) |
| P2 | cattle_canada.db | statcan_greenhouse_ops | Column 'TERMINATED' has 100% NULL/empty values (2280/2280) |
| P2 | cattle_canada.db | statcan_greenhouse_ops | Column 'DECIMALS' has 100% NULL/empty values (2280/2280) |
| P2 | cattle_canada.db | statcan_greenhouse_plants | Column 'DGUID' has 100% NULL/empty values (10901/10901) |
| P2 | cattle_canada.db | statcan_greenhouse_plants | Column 'STATUS' has 100% NULL/empty values (10901/10901) |
| P2 | cattle_canada.db | statcan_greenhouse_plants | Column 'SYMBOL' has 100% NULL/empty values (10901/10901) |
| P2 | cattle_canada.db | statcan_greenhouse_plants | Column 'TERMINATED' has 100% NULL/empty values (10901/10901) |
| P2 | cattle_canada.db | statcan_greenhouse_plants | Column 'DECIMALS' has 100% NULL/empty values (10901/10901) |
| P2 | cattle_canada.db | statcan_crop_acreage | Column 'DGUID' has 100% NULL/empty values (4041/4041) |
| P2 | cattle_canada.db | statcan_crop_acreage | Column 'STATUS' has 100% NULL/empty values (4041/4041) |
| P2 | cattle_canada.db | statcan_crop_acreage | Column 'SYMBOL' has 100% NULL/empty values (4041/4041) |
| P2 | cattle_canada.db | statcan_crop_acreage | Column 'TERMINATED' has 100% NULL/empty values (4041/4041) |
| P2 | cattle_canada.db | statcan_crop_acreage | Column 'DECIMALS' has 100% NULL/empty values (4041/4041) |
| P2 | cattle_canada.db | statcan_seed_crush | Column 'DGUID' has 100% NULL/empty values (108/108) |
| P2 | cattle_canada.db | statcan_seed_crush | Column 'STATUS' has 100% NULL/empty values (108/108) |
| P2 | cattle_canada.db | statcan_seed_crush | Column 'SYMBOL' has 100% NULL/empty values (108/108) |
| P2 | cattle_canada.db | statcan_seed_crush | Column 'TERMINATED' has 100% NULL/empty values (108/108) |
| P2 | cattle_canada.db | statcan_seed_crush | Column 'DECIMALS' has 100% NULL/empty values (108/108) |
| P2 | cattle_canada.db | statcan_cattle_inventory | Column 'DGUID' has 100% NULL/empty values (23645/23645) |
| P2 | cattle_canada.db | statcan_cattle_inventory | Column 'STATUS' has 100% NULL/empty values (23645/23645) |
| P2 | cattle_canada.db | statcan_cattle_inventory | Column 'SYMBOL' has 100% NULL/empty values (23645/23645) |
| P2 | cattle_canada.db | statcan_cattle_inventory | Column 'TERMINATED' has 100% NULL/empty values (23645/23645) |
| P2 | cattle_canada.db | statcan_cattle_inventory | Column 'DECIMALS' has 100% NULL/empty values (23645/23645) |
| P2 | cattle_canada.db | statcan_cattle_supply_disp | Column 'DGUID' has 100% NULL/empty values (1456/1456) |
| P2 | cattle_canada.db | statcan_cattle_supply_disp | Column 'STATUS' has 100% NULL/empty values (1456/1456) |
| P2 | cattle_canada.db | statcan_cattle_supply_disp | Column 'SYMBOL' has 100% NULL/empty values (1456/1456) |
| P2 | cattle_canada.db | statcan_cattle_supply_disp | Column 'TERMINATED' has 100% NULL/empty values (1456/1456) |
| P2 | cattle_canada.db | statcan_cattle_supply_disp | Column 'DECIMALS' has 100% NULL/empty values (1456/1456) |
| P2 | cattle_canada.db | statcan_livestock_value_per_head | Column 'DGUID' has 100% NULL/empty values (880/880) |
| P2 | cattle_canada.db | statcan_livestock_value_per_head | Column 'STATUS' has 100% NULL/empty values (880/880) |
| P2 | cattle_canada.db | statcan_livestock_value_per_head | Column 'SYMBOL' has 100% NULL/empty values (880/880) |
| P2 | cattle_canada.db | statcan_livestock_value_per_head | Column 'TERMINATED' has 100% NULL/empty values (880/880) |
| P2 | cattle_canada.db | statcan_livestock_value_per_head | Column 'DECIMALS' has 100% NULL/empty values (880/880) |
| P2 | cattle_canada.db | statcan_hog_carcass_grades | Column 'DGUID' has 100% NULL/empty values (333/333) |
| P2 | cattle_canada.db | statcan_hog_carcass_grades | Column 'STATUS' has 100% NULL/empty values (333/333) |
| P2 | cattle_canada.db | statcan_hog_carcass_grades | Column 'SYMBOL' has 100% NULL/empty values (333/333) |
| P2 | cattle_canada.db | statcan_hog_carcass_grades | Column 'TERMINATED' has 100% NULL/empty values (333/333) |
| P2 | cattle_canada.db | statcan_hog_carcass_grades | Column 'DECIMALS' has 100% NULL/empty values (333/333) |
| P2 | cattle_canada.db | statcan_sheep_supply_disp | Column 'DGUID' has 100% NULL/empty values (399/399) |
| P2 | cattle_canada.db | statcan_sheep_supply_disp | Column 'STATUS' has 100% NULL/empty values (399/399) |
| P2 | cattle_canada.db | statcan_sheep_supply_disp | Column 'SYMBOL' has 100% NULL/empty values (399/399) |
| P2 | cattle_canada.db | statcan_sheep_supply_disp | Column 'TERMINATED' has 100% NULL/empty values (399/399) |
| P2 | cattle_canada.db | statcan_sheep_supply_disp | Column 'DECIMALS' has 100% NULL/empty values (399/399) |
| P2 | cattle_canada.db | statcan_hog_stats | Column 'DGUID' has 100% NULL/empty values (5291/5291) |
| P2 | cattle_canada.db | statcan_hog_stats | Column 'STATUS' has 100% NULL/empty values (5291/5291) |
| P2 | cattle_canada.db | statcan_hog_stats | Column 'SYMBOL' has 100% NULL/empty values (5291/5291) |
| P2 | cattle_canada.db | statcan_hog_stats | Column 'TERMINATED' has 100% NULL/empty values (5291/5291) |
| P2 | cattle_canada.db | statcan_hog_stats | Column 'DECIMALS' has 100% NULL/empty values (5291/5291) |
| P2 | cattle_canada.db | statcan_farm_product_prices | Column 'DGUID' has 100% NULL/empty values (30961/30961) |
| P2 | cattle_canada.db | statcan_farm_product_prices | Column 'STATUS' has 100% NULL/empty values (30961/30961) |
| P2 | cattle_canada.db | statcan_farm_product_prices | Column 'SYMBOL' has 100% NULL/empty values (30961/30961) |
| P2 | cattle_canada.db | statcan_farm_product_prices | Column 'TERMINATED' has 100% NULL/empty values (30961/30961) |
| P2 | cattle_canada.db | statcan_farm_product_prices | Column 'DECIMALS' has 100% NULL/empty values (30961/30961) |
| P2 | cattle_mla.db | mla_report4_yardings | Column 'report_date' has 100% NULL/empty values (45247/45247) |
| P2 | cattle_new_zealand.db | nz_livestock | Column 'unit' has 100% NULL/empty values (19626/19626) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_8' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_9' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_10' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_11' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_12' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_13' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_14' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_15' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_16' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_17' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_18' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_19' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_20' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_21' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_22' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_23' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_24' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_bovinos | Column 'col_25' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_8' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_9' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_10' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_11' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_12' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_13' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_14' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_15' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_16' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_17' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_18' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_19' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_20' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_21' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_22' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_23' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_24' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_slaughter_ovinos | Column 'col_25' has 100% NULL/empty values (1126/1126) |
| P2 | cattle_uruguay.db | inac_weekly_dressing_grafico | Column 'value_4' has 100% NULL/empty values (66/66) |
| P2 | cattle_uruguay.db | inac_weekly_dressing_grafico | Column 'value_5' has 100% NULL/empty values (66/66) |
| P2 | cattle_uruguay.db | inac_monthly_weights_bovinos | Column 'col_6' has 100% NULL/empty values (2972/2982) |
| P2 | cattle_uruguay.db | inac_monthly_weights_bovinos | Column 'live_weight_kg' has 3 negative values |
| P2 | cattle_uruguay.db | inac_monthly_weights_bovinos | Column 'hook_weight_kg' has 3 negative values |
| P2 | cattle_uruguay.db | inac_exportacion_producto | Column 'n1' has 94% NULL/empty values (495/524) |
| P2 | cattle_uruguay.db | inac_faena_bovinos_mensual | Column 'novillos_py' has 100% NULL/empty values (185/185) |
| P2 | cattle_uruguay.db | inac_faena_bovinos_mensual | Column 'vacas_py' has 100% NULL/empty values (185/185) |
| P2 | cattle_uruguay.db | inac_faena_bovinos_mensual | Column 'terneros_py' has 100% NULL/empty values (185/185) |
| P2 | cattle_uruguay.db | inac_faena_bovinos_mensual | Column 'toros_py' has 100% NULL/empty values (185/185) |
| P2 | cattle_uruguay.db | inac_faena_bovinos_mensual | Column 'total_py' has 100% NULL/empty values (185/185) |
| P2 | cattle_usa.db | usda_feeder_supply | Column 'amount' has 9 negative values |
| P2 | cattle_usa.db | usda_heifers_herd | Column 'amount' has 8 negative values |
| P2 | cattle_usa.db | usda_cattle_feeding | Column 'amount' has 7 negative values |
| P2 | cattle_usa.db | nass_cattle_data | Column 'county_name' has 100% NULL/empty values (423560/423560) |
| P2 | cattle_usa.db | nass_cattle_data | Column 'domaincat_desc' has 96% NULL/empty values (405128/423560) |
| P2 | cattle_usa.db | usda_cattle_all_inventory | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_cattle_calf_crop | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_cattle_cows | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_cattle_heifers | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_cattle_inshipments | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_cattle_inventory | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_cattle_marketings | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_cattle_steers | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_avg_dressed_weight | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_avg_live_weight | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_calves_commercial | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_cattle_commercial | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_cattle_fi | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_hogs_fi | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_pct_change | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_red_meat_comm | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_red_meat_prod | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_red_meat_prod_state | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_slaughter_sheep_fi | Possible encoding issue: replacement character (\ufffd) found |
| P2 | cattle_usa.db | usda_livestock_slaughter | Possible encoding issue: replacement character (\ufffd) found |

## 4. 修复建议

### P0 问题（严重 — 必须立即修复）
- **fetch_state 空表**: 运行 `backfill_fetch_state.py` 回填增量标记

### P1 问题（重要 — 应尽快修复）
- **col_X 列名**: 运行 `migrate_uruguay_columns.py` 重命名列
- **Australia 0 行数据流**: 检查 ABS dataflow ID 是否已更新，标记 deprecated
- **空表**: 确认数据源是否可用，或标记为 deprecated

### P2 问题（中等 — 计划修复）
- **NULL 值过多**: 检查数据源是否提供该字段，或调整导入逻辑
- **负数数值**: 验证是否为合理的负值（如差额），或修复数据源
- **重复行**: 检查去重逻辑是否正常工作
- **编码问题**: 检查数据源的字符编码设置

### P3 问题（轻微 — 可选修复）
- **未来日期**: 可能是预测数据，确认后可保留
- **mojibake**: 检查数据源编码，可能需要 UTF-8 转换

## 5. 已执行的修复

| 修复项 | 脚本/文件 | 状态 |
|--------|-----------|------|
| fetch_state 回填 | backfill_fetch_state.py | ✅ 已创建 |
| brazil_secex 双 fetchone bug | brazil_secex.py | ✅ 已修复 |
| Australia deprecated flows | australia_abs.py | ✅ 已标记 |
| Uruguay 列名映射 | uruguay_adapter.py + migrate_uruguay_columns.py | ✅ 已创建 |
| comtrade 重复表 | comtrade_adapter.py + cleanup_comtrade.py | ✅ 已创建 |
