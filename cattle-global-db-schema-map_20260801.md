# 数据库名称 / 数据源 / 表 / 字段对照表

**生成时间**: 2026-08-01 **数据目录**: `data/cattle_global/` **数据源总数**: 44 个 source_name → 20 个 DB 文件

## 一、数据源 → 数据库文件映射总表

| source_name              | DB 文件                  | 前端 Tab        | 说明 |
| ------------------------ | ------------------------ | --------------- | ---- |
| `agridata`               | `cattle_europe.db`       | Europe          |      |
| `ams_lmr`                | `cattle_usa.db`          | -               |      |
| `argentina`              | `cattle_argentina.db`    | Argentina       |      |
| `australia`              | `cattle_australia.db`    | Australia       |      |
| `brazil`                 | `cattle_brazil.db`       | Brazil          |      |
| `canada`                 | `cattle_canada.db`       | Canada          |      |
| `cftc_cot`               | `cattle_usa.db`          | -               |      |
| `climate`                | `cattle_climate.db`      | Climate         |      |
| `cold_storage`           | `cattle_usa.db`          | -               |      |
| `comtrade`               | `cattle_comtrade.db`     | 14国跨国        |      |
| `ers_feed_grains`        | `cattle_usa.db`          | -               |      |
| `ers_livestock_outlook`  | `cattle_usa.db`          | -               |      |
| `europe`                 | `cattle_europe.db`       | Europe          |      |
| `fao`                    | `cattle_fao.db`          | 7国跨国         |      |
| `fas_gats`               | `cattle_usa.db`          | -               |      |
| `fas_psd`                | `global_psd.db`          | -               |      |
| `gee_ndvi`               | `cattle_climate.db`      | -               |      |
| `grace`                  | `cattle_climate.db`      | -               |      |
| `grain_futures`          | `cattle_climate.db`      | Climate         |      |
| `imf_weo`                | `cattle_global.db`       | -               |      |
| `japan`                  | `cattle_japan.db`        | Japan           |      |
| `japan_estat`            | `cattle_japan.db`        | -               |      |
| `korea`                  | `cattle_korea.db`        | Korea           |      |
| `mars`                   | `cattle_usa.db`          | USA             |      |
| `mexico`                 | `cattle_mexico.db`       | Mexico          |      |
| `mla`                    | `cattle_mla.db`          | Australia(跨库) |      |
| `nass_cattle_inventory`  | `cattle_usa.db`          | -               |      |
| `nass_pasture_condition` | `cattle_usa.db`          | -               |      |
| `nass_pasture_crop`      | `cattle_usa.db`          | -               |      |
| `new_zealand`            | `cattle_new_zealand.db`  | New Zealand     |      |
| `oecd`                   | `cattle_global.db`       | Global          |      |
| `paraguay`               | `cattle_paraguay.db`     | Paraguay        |      |
| `pasture_ndvi`           | `cattle_climate.db`      | -               |      |
| `pasture_pdsi`           | `cattle_climate.db`      | -               |      |
| `pasture_spei`           | `cattle_climate.db`      | -               |      |
| `pasture_weather`        | `cattle_climate.db`      | -               |      |
| `pasture_weather_125`    | `cattle_climate.db`      | -               |      |
| `south_africa`           | `cattle_south_africa.db` | South Africa    |      |
| `uk`                     | `cattle_uk.db`           | UK              |      |
| `uruguay`                | `cattle_uruguay.db`      | Uruguay         |      |
| `us_drought`             | `cattle_usa.db`          | -               |      |
| `usa`                    | `cattle_usa.db`          | USA             |      |
| `wasde`                  | `cattle_climate.db`      | Global/USA      |      |
| `wb_pink_sheet`          | `cattle_climate.db`      | -               |      |

## 二、逐 DB 表结构详细

### 📦 cattle_argentina.db

- **数据源**: `argentina`
- **表数**: 27

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_meta_crawl` | 24 | 10 | id, source_key, cn_name, table_name, file_path, row_count, inserted, skipped, crawled_at, note |
| `_meta_table_info` | 6 | 10 | table_name, source_key, source_url, cn_name, source_title, source_title_cn, unit, currency, description, updated_at |
| `_meta_translation` | 74 | 4 | source_table, source_column, cn_column, cn_alias |
| `fetch_state` | 29 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `ipcva_avg_weights` | 311 | 10 | Período, Novillos, Novillitos, Toros, Vacas, Vaquillonas, Terneros, Terneras, Peso_Promedio, row_hash |
| `ipcva_consumer_prices` | 436 | 30 | Período, Asado, Paleta, Carne_picada, Nalga, Cuadril, Bife_angosto, Hamburguesas, Pollo_entero, Bife_Ancho, Bola_de_Lomo, Carnaza_Común, Cuadrada, Falda, Hamburguesas_caseras, Hamburguesas_cong_4u, Lomo, Osobuco, Peceto, Pechito_de_cerdo, Picada_Común, Picada_Especial, Roast_Beef, Tapa_de_Nalga, Vacío, Colita_de_cuadril, Matambre, Tapa_de_asado, Tortuguita, row_hash |
| `ipcva_consumption` | 67 | 15 | Año, Enero, Febrero, Marzo, Abril, Mayo, Junio, Julio, Agosto, Septiembre, Octubre, Noviembre, Diciembre, Promedio, row_hash |
| `ipcva_precios_gancho` | 1,116 | 6 | date, Expor_480, Consumo_420_440, Especial_a_buena, Manufactura, row_hash |
| `ipcva_precios_pie` | 1,116 | 9 | date, 390_430, 431_460, 461_490, 491_520, 520, Novillo_de_Exportación, Especiales, row_hash |
| `ipcva_production` | 311 | 22 | Periodo, Novillos, Novillitos, Toros, Vacas, Vaquillonas, Terneros, Terneras, Sin_Clasificar, Total_MensualTN_res_c_hueso, TN_res_c_huesoacum_anual, Mes_Anterior, Año_Anterior, Novillos_pct, Novillitos_pct, Toros_pct, Vacas_pct, Vaquillonas_pct, Terneros_pct, Terneras_pct, Sin_Clasificar_pct, row_hash |
| `mag_analitico_precios` | 371,928 | 11 | categoría, raza, cotas, precio, cabezas, kgs, prom, cab, cab_acum, fecha, row_hash |
| `mag_arrendamientos` | 1,222 | 5 | fecha, cab_ingresadas, importe, índice_arrendamiento, row_hash |
| `mag_entrada_consignatario` | 29,348 | 8 | fecha, consignatario_code, consignatario_name, en_pie, muertos, caidos, total, row_hash |
| `mag_entrada_provincia` | 9,489 | 8 | provincia, en_pie, muertos, caidos, total, porcentaje, fecha, row_hash |
| `mag_igmag` | 1,223 | 5 | fecha, cab_ingresadas, importe, i_g_m_a_g, row_hash |
| `mag_movimientos` | 4,933 | 6 | col, en_pie, muertos, caídos, fecha, row_hash |
| `mag_novillitos_401` | 745 | 10 | fecha, fecha_p_r_e_c_i_o_s_máximo, p_r_e_c_i_o_s_p_r_e_c_i_o_s_mínimo, p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom, p_r_e_c_i_o_s_p_r_e_c_i_o_s_med, p_r_e_c_i_o_s_total_cabezas, total_total_kgs, total_kgs_cab, kgs_total_importe, row_hash |
| `mag_precios_categoria` | 27,565 | 11 | categoría, precios_mínimo, precios_máximo, precios_promedio, precios_mediana, totales_cabezas, totales_importe, totales_kgs, prom_kgs, fecha, row_hash |
| `mag_precios_ruca` | 28,308 | 11 | categoria, precios_mínimo, precios_máximo, precios_promedio, precios_mediana, totales_cabezas, totales_importe, totales_kgs, prom_kgs, fecha, row_hash |
| `mag_resumen_precios` | 4,813 | 13 | categoría, categoría_raza, raza_cotas, cotas_p_r_e_c_i_o_s_máximo, p_r_e_c_i_o_s_p_r_e_c_i_o_s_mínimo, p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom, p_r_e_c_i_o_s_p_r_e_c_i_o_s_med, p_r_e_c_i_o_s_total_cabezas, total_total_kgs, total_kgs_cab, kgs_total_importe, fecha, row_hash |
| `mag_totales_cabezas` | 1,223 | 5 | fecha, cab_ingresadas, importe, i_n_m_a_g, row_hash |
| `magyp_cattle_price` | 89 | 12 | id, row_hash, period, year, month, crawled_at, Mes/Año, TERNERO / Precio (KgVivo en Pesos), LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos), NOVILLOS / Precio (KgVivo en Pesos), NOVILLOS / Precio (Kg Vivo en Dólares), MINORISTA / Precio integrado 4 cortes INDEC [$/Kg] |
| `magyp_cattle_slaughter` | 86 | 17 | id, row_hash, period, year, month, crawled_at, Mes/Año, TRANSFORMACIÓN / Faena Total País (Cabezas), TRANSFORMACIÓN / % Hembras, TRANSFORMACIÓN / Producción (en miles de toneladas res con hueso), TRANSFORMACIÓN / Peso promedio Res, CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas, CLASIFICACIÓN POR SEXO Y EDAD / Vacas, CLASIFICACIÓN POR SEXO Y EDAD / MEJ, CLASIFICACIÓN POR SEXO Y EDAD / Novillitos, CLASIFICACIÓN POR SEXO Y EDAD / Novillos, CLASIFICACIÓN POR SEXO Y EDAD / Toros |
| `magyp_industry_indicators` | 437 | 22 | id, row_hash, period, year, month, crawled_at, Mes/Año, TRANSFORMACIÓN / Faena Total País (Cabezas), TRANSFORMACIÓN / % Hembras, TRANSFORMACIÓN / Producción (en miles de toneladas res con hueso), TRANSFORMACIÓN / Peso promedio Res, TERNERO 160-180 / Precio (KgVivo en Pesos), LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos), NOVILLOS / Precio (KgVivo en Pesos), NOVILLOS / Precio (Kg Vivo en Dólares), MINORISTA / Precio integrado 4 cortes INDEC [$/Kg], MERCADO INTERNO / Consumo Aparente (en miles de toneladas res c/hueso), MERCADO INTERNO / Consumo per Capita (Kg./Hab.), MERCADO INTERNO / PER CAPITA - PROMEDIO MOVIL |
| [kg./hab./año], EXPORTACION DE CARNE VACUNA / Volumen (en toneladas equivalentes res con hueso), EXPORTACION DE CARNE VACUNA / Valor (en Miles de USD), EXPORTACION DE CARNE VACUNA / Precio (USD/toneladas res c/hueso) |
| `magyp_international_price` | 139 | 13 | id, row_hash, period, year, month, crawled_at, Mes y año, EE.UU / Novillo Choice, EE.UU / Vaquillona Choice, Canadá / Novillo, Canadá / Vaquillona, Australia / Novillo (1), Australia / Novillo (2) |
| `magyp_mercosur_price` | 139 | 13 | id, row_hash, period, year, month, crawled_at, Mes y año, Argentina, Brasil - SP (San Pablo), Brasil - MT (Rondonópolis), Brasil - MS (Três Lagoas), Uruguay, Paraguay |
| `magyp_monthly_summary` | 126 | 18 | id, row_hash, period, year, month, crawled_at, Periodo, Periodo_2_es, Periodo_2_zh, IGMAG, Novillos, Novillitos, Vacas, Vaquillonas, Terneros, Terneras, Toros, MEJ |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_meta_crawl` (24 行)

| 列名         | 类型 | 非空 | 主键 | 样本值                                                   |
| ------------ | ---- | ---- | ---- | -------------------------------------------------------- |
| `id`         | INT  | 否   | 否   | 1                                                        |
| `source_key` | TEXT | 否   | 否   | industry_indicators                                      |
| `cn_name`    | TEXT | 否   | 否   | 行业指标仪表盘（牛只月度指标1990起）                     |
| `table_name` | TEXT | 否   | 否   | industry_indicators                                      |
| `file_path`  | TEXT | 否   | 否   | C:\Users\Scarcity\Desktop\海外牛肉市场\download\indicado |
| `row_count`  | INT  | 否   | 否   | 437                                                      |
| `inserted`   | INT  | 否   | 否   | 437                                                      |
| `skipped`    | INT  | 否   | 否   | 0                                                        |
| `crawled_at` | TEXT | 否   | 否   | 2026-07-01 03:41:30                                      |
| `note`       | TEXT | 否   | 否   |                                                          |

#### `_meta_table_info` (6 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `table_name` | TEXT | 否 | 否 | industry_indicators |
| `source_key` | TEXT | 否 | 否 | industry_indicators |
| `source_url` | TEXT | 否 | 否 | https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/ |
| `cn_name` | TEXT | 否 | 否 | 行业指标仪表盘（牛只月度指标1990起） |
| `source_title` | TEXT | 否 | 否 | Planilla de Indicadores Bovinos - Mensual (desde 1 |
| `source_title_cn` | TEXT | 否 | 否 | 牛只指标月度数据表（1990 年起） |
| `unit` | TEXT | 否 | 否 | 混合单位：头 / 千吨(带骨胴体) / 公斤 / 美元·比索 |
| `currency` | TEXT | 否 | 否 | 阿根廷比索(ARS) / 美元(USD) 混用 |
| `description` | TEXT | 否 | 否 | 阿根廷农牧渔业部发布的牛只行业综合指标仪表盘。按月统计全产业链指标，涵盖：屠宰头数(TRANSFOR |
| `updated_at` | TEXT | 否 | 否 | 2026-07-06 16:45:22 |

#### `_meta_translation` (74 行)

| 列名            | 类型 | 非空 | 主键 | 样本值              |
| --------------- | ---- | ---- | ---- | ------------------- |
| `source_table`  | TEXT | 否   | 否   | industry_indicators |
| `source_column` | TEXT | 否   | 否   | Mes/Año             |
| `cn_column`     | TEXT | 否   | 否   | 月份                |
| `cn_alias`      | TEXT | 否   | 否   | NULL                |

#### `fetch_state` (29 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | argentina_magyp     |
| `dataset`        | TEXT    | 否   | 是   | industry_indicators |
| `slice_key`      | TEXT    | 否   | 是   | latest              |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 0                   |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-21 08:02:29 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

#### `ipcva_avg_weights` (311 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `Período`       | TEXT | 否   | 否   | Ene-99                           |
| `Novillos`      | REAL | 否   | 否   | 280.0                            |
| `Novillitos`    | REAL | 否   | 否   | 205.0                            |
| `Toros`         | REAL | 否   | 否   | 355.0                            |
| `Vacas`         | REAL | 否   | 否   | 235.0                            |
| `Vaquillonas`   | REAL | 否   | 否   | 174.0                            |
| `Terneros`      | REAL | 否   | 否   | 127.0                            |
| `Terneras`      | REAL | 否   | 否   | 127.0                            |
| `Peso_Promedio` | REAL | 否   | 否   | NULL                             |
| `row_hash`      | TEXT | 否   | 是   | a57bcf3e0afd4404ba816377c7d85752 |

#### `ipcva_consumer_prices` (436 行)

| 列名                   | 类型 | 非空 | 主键 | 样本值                           |
| ---------------------- | ---- | ---- | ---- | -------------------------------- |
| `Período`              | TEXT | 否   | 否   | Ene-90                           |
| `Asado`                | REAL | 否   | 否   | 2146.18                          |
| `Paleta`               | REAL | 否   | 否   | 2550.36                          |
| `Carne_picada`         | REAL | 否   | 否   | 1816.63                          |
| `Nalga`                | REAL | 否   | 否   | 2812.97                          |
| `Cuadril`              | REAL | 否   | 否   | 3025.6                           |
| `Bife_angosto`         | REAL | 否   | 否   | 2693.3                           |
| `Hamburguesas`         | REAL | 否   | 否   | NULL                             |
| `Pollo_entero`         | REAL | 否   | 否   | 1861.55                          |
| `Bife_Ancho`           | REAL | 否   | 否   | NULL                             |
| `Bola_de_Lomo`         | REAL | 否   | 否   | NULL                             |
| `Carnaza_Común`        | REAL | 否   | 否   | NULL                             |
| `Cuadrada`             | REAL | 否   | 否   | NULL                             |
| `Falda`                | REAL | 否   | 否   | NULL                             |
| `Hamburguesas_caseras` | REAL | 否   | 否   | NULL                             |
| `Hamburguesas_cong_4u` | REAL | 否   | 否   | NULL                             |
| `Lomo`                 | REAL | 否   | 否   | NULL                             |
| `Osobuco`              | REAL | 否   | 否   | NULL                             |
| `Peceto`               | REAL | 否   | 否   | NULL                             |
| `Pechito_de_cerdo`     | REAL | 否   | 否   | NULL                             |
| `Picada_Común`         | REAL | 否   | 否   | NULL                             |
| `Picada_Especial`      | REAL | 否   | 否   | NULL                             |
| `Roast_Beef`           | REAL | 否   | 否   | NULL                             |
| `Tapa_de_Nalga`        | REAL | 否   | 否   | NULL                             |
| `Vacío`                | REAL | 否   | 否   | NULL                             |
| `Colita_de_cuadril`    | REAL | 否   | 否   | NULL                             |
| `Matambre`             | REAL | 否   | 否   | NULL                             |
| `Tapa_de_asado`        | REAL | 否   | 否   | NULL                             |
| `Tortuguita`           | REAL | 否   | 否   | NULL                             |
| `row_hash`             | TEXT | 否   | 是   | af7a6062da8ad70eeb6e63e3ed2b4a8b |

#### `ipcva_consumption` (67 行)

| 列名         | 类型 | 非空 | 主键 | 样本值                           |
| ------------ | ---- | ---- | ---- | -------------------------------- |
| `Año`        | REAL | 否   | 否   | 1958.0                           |
| `Enero`      | REAL | 否   | 否   | 98.4                             |
| `Febrero`    | REAL | 否   | 否   | 98.4                             |
| `Marzo`      | REAL | 否   | 否   | 98.4                             |
| `Abril`      | REAL | 否   | 否   | 98.4                             |
| `Mayo`       | REAL | 否   | 否   | 98.4                             |
| `Junio`      | REAL | 否   | 否   | 98.4                             |
| `Julio`      | REAL | 否   | 否   | 98.4                             |
| `Agosto`     | REAL | 否   | 否   | 98.4                             |
| `Septiembre` | REAL | 否   | 否   | 98.4                             |
| `Octubre`    | REAL | 否   | 否   | 98.4                             |
| `Noviembre`  | REAL | 否   | 否   | 98.4                             |
| `Diciembre`  | REAL | 否   | 否   | 98.4                             |
| `Promedio`   | REAL | 否   | 否   | 98.4                             |
| `row_hash`   | TEXT | 否   | 是   | cb06f630551dd76675a74bf940b8711f |

#### `ipcva_precios_gancho` (1,116 行)

| 列名               | 类型 | 非空 | 主键 | 样本值                           |
| ------------------ | ---- | ---- | ---- | -------------------------------- |
| `date`             | TEXT | 否   | 否   | 16-ago-04                        |
| `Expor_480`        | REAL | 否   | 否   | NULL                             |
| `Consumo_420_440`  | REAL | 否   | 否   | NULL                             |
| `Especial_a_buena` | REAL | 否   | 否   | NULL                             |
| `Manufactura`      | REAL | 否   | 否   | NULL                             |
| `row_hash`         | TEXT | 否   | 是   | f4f6ddb70cf5a041e345c12dabe15900 |

#### `ipcva_precios_pie` (1,116 行)

| 列名                     | 类型 | 非空 | 主键 | 样本值                           |
| ------------------------ | ---- | ---- | ---- | -------------------------------- |
| `date`                   | TEXT | 否   | 否   | 16-ago-04                        |
| `390_430`                | REAL | 否   | 否   | 0.84                             |
| `431_460`                | REAL | 否   | 否   | 0.84                             |
| `461_490`                | REAL | 否   | 否   | 0.84                             |
| `491_520`                | REAL | 否   | 否   | 0.81                             |
| `520`                    | REAL | 否   | 否   | 0.8                              |
| `Novillo_de_Exportación` | REAL | 否   | 否   | NULL                             |
| `Especiales`             | REAL | 否   | 否   | 0.74                             |
| `row_hash`               | TEXT | 否   | 是   | a9999c9f731a2f0cd0b3669ce27cf939 |

#### `ipcva_production` (311 行)

| 列名                          | 类型 | 非空 | 主键 | 样本值                           |
| ----------------------------- | ---- | ---- | ---- | -------------------------------- |
| `Periodo`                     | TEXT | 否   | 否   | Ene-99                           |
| `Novillos`                    | REAL | 否   | 否   | 103003.0                         |
| `Novillitos`                  | REAL | 否   | 否   | 34401.0                          |
| `Toros`                       | REAL | 否   | 否   | 4261.0                           |
| `Vacas`                       | REAL | 否   | 否   | 28793.0                          |
| `Vaquillonas`                 | REAL | 否   | 否   | 33063.0                          |
| `Terneros`                    | REAL | 否   | 否   | 2609.0                           |
| `Terneras`                    | REAL | 否   | 否   | 8477.0                           |
| `Sin_Clasificar`              | REAL | 否   | 否   | 0.0                              |
| `Total_MensualTN_res_c_hueso` | REAL | 否   | 否   | 214607.0                         |
| `TN_res_c_huesoacum_anual`    | REAL | 否   | 否   | 214607.0                         |
| `Mes_Anterior`                | REAL | 否   | 否   | NULL                             |
| `Año_Anterior`                | REAL | 否   | 否   | NULL                             |
| `Novillos_pct`                | REAL | 否   | 否   | 48.0                             |
| `Novillitos_pct`              | REAL | 否   | 否   | 16.03                            |
| `Toros_pct`                   | REAL | 否   | 否   | 1.99                             |
| `Vacas_pct`                   | REAL | 否   | 否   | 13.42                            |
| `Vaquillonas_pct`             | REAL | 否   | 否   | 15.41                            |
| `Terneros_pct`                | REAL | 否   | 否   | 1.22                             |
| `Terneras_pct`                | REAL | 否   | 否   | 3.95                             |
| `Sin_Clasificar_pct`          | REAL | 否   | 否   | 0.0                              |
| `row_hash`                    | TEXT | 否   | 是   | 2824249ec87e12bc43e22b7a643eaeff |

#### `mag_analitico_precios` (371,928 行)

| 列名        | 类型 | 非空 | 主键 | 样本值                           |
| ----------- | ---- | ---- | ---- | -------------------------------- |
| `categoría` | TEXT | 否   | 否   | NOVILLOS                         |
| `raza`      | TEXT | 否   | 否   | MESTIZO                          |
| `cotas`     | TEXT | 否   | 否   | 431/460                          |
| `precio`    | REAL | 否   | 否   | 2500.0                           |
| `cabezas`   | REAL | 否   | 否   | 1.0                              |
| `kgs`       | REAL | 否   | 否   | 435.0                            |
| `prom`      | REAL | 否   | 否   | 435.0                            |
| `cab`       | REAL | 否   | 否   | 0.3                              |
| `cab_acum`  | REAL | 否   | 否   | 0.3                              |
| `fecha`     | TEXT | 否   | 否   | 2026-07-25                       |
| `row_hash`  | TEXT | 否   | 是   | 592337a4dc92f540c61283027d0b869b |

#### `mag_arrendamientos` (1,222 行)

| 列名                   | 类型 | 非空 | 主键 | 样本值                           |
| ---------------------- | ---- | ---- | ---- | -------------------------------- |
| `fecha`                | TEXT | 否   | 否   | 2023-12-19                       |
| `cab_ingresadas`       | REAL | 否   | 否   | 10012.0                          |
| `importe`              | REAL | 否   | 否   | 5211520225.0                     |
| `índice_arrendamiento` | REAL | 否   | 否   | 1445.352                         |
| `row_hash`             | TEXT | 否   | 是   | f6da0cc5a20c6af1b774c97e88b90f55 |

#### `mag_entrada_consignatario` (29,348 行)

| 列名                 | 类型 | 非空 | 主键 | 样本值                           |
| -------------------- | ---- | ---- | ---- | -------------------------------- |
| `fecha`              | TEXT | 否   | 否   | 2022-01-04                       |
| `consignatario_code` | TEXT | 否   | 否   | 445                              |
| `consignatario_name` | TEXT | 否   | 否   | A. J. MENDIZABAL Y CIA. S.A.     |
| `en_pie`             | REAL | 否   | 否   | 202.0                            |
| `muertos`            | REAL | 否   | 否   | 0.0                              |
| `caidos`             | REAL | 否   | 否   | 0.0                              |
| `total`              | REAL | 否   | 否   | 202.0                            |
| `row_hash`           | TEXT | 否   | 是   | a5c3ffb09c12695b8601c7c44ecbb018 |

#### `mag_entrada_provincia` (9,489 行)

| 列名         | 类型 | 非空 | 主键 | 样本值                           |
| ------------ | ---- | ---- | ---- | -------------------------------- |
| `provincia`  | TEXT | 否   | 否   | BUENOS AIRES                     |
| `en_pie`     | REAL | 否   | 否   | 4741.0                           |
| `muertos`    | REAL | 否   | 否   | 3.0                              |
| `caidos`     | REAL | 否   | 否   | 1.0                              |
| `total`      | REAL | 否   | 否   | 4745.0                           |
| `porcentaje` | REAL | 否   | 否   | 85.39                            |
| `fecha`      | TEXT | 否   | 否   | 2026-07-25                       |
| `row_hash`   | TEXT | 否   | 是   | 4275a41221e9e5565e6e65fdd2d8a26a |

#### `mag_igmag` (1,223 行)

| 列名             | 类型 | 非空 | 主键 | 样本值                           |
| ---------------- | ---- | ---- | ---- | -------------------------------- |
| `fecha`          | TEXT | 否   | 否   | 2023-12-19                       |
| `cab_ingresadas` | REAL | 否   | 否   | 10012.0                          |
| `importe`        | REAL | 否   | 否   | 5211520225.0                     |
| `i_g_m_a_g`      | REAL | 否   | 否   | 1293.612                         |
| `row_hash`       | TEXT | 否   | 是   | da0470511e30032f41085dc82d591060 |

#### `mag_movimientos` (4,933 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `col`      | REAL | 否   | 否   | 0.0                              |
| `en_pie`   | REAL | 否   | 否   | 0.0                              |
| `muertos`  | REAL | 否   | 否   | 0.0                              |
| `caídos`   | REAL | 否   | 否   | 0.0                              |
| `fecha`    | TEXT | 否   | 否   | 2026-07-25                       |
| `row_hash` | TEXT | 否   | 是   | 8a2bd0d5a2dbef566fa299134f797d27 |

#### `mag_novillitos_401` (745 行)

| 列名                                 | 类型 | 非空 | 主键 | 样本值                           |
| ------------------------------------ | ---- | ---- | ---- | -------------------------------- |
| `fecha`                              | TEXT | 否   | 否   | 2023-12-18                       |
| `fecha_p_r_e_c_i_o_s_máximo`         | REAL | 否   | 否   | 1770.0                           |
| `p_r_e_c_i_o_s_p_r_e_c_i_o_s_mínimo` | REAL | 否   | 否   | 1270.0                           |
| `p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom`   | REAL | 否   | 否   | 1620.274                         |
| `p_r_e_c_i_o_s_p_r_e_c_i_o_s_med`    | REAL | 否   | 否   | 1700.0                           |
| `p_r_e_c_i_o_s_total_cabezas`        | REAL | 否   | 否   | 170.0                            |
| `total_total_kgs`                    | REAL | 否   | 否   | 70050.0                          |
| `total_kgs_cab`                      | REAL | 否   | 否   | 412.0                            |
| `kgs_total_importe`                  | REAL | 否   | 否   | 113500200.0                      |
| `row_hash`                           | TEXT | 否   | 是   | 0ab4d461b32c4c38d7aada04625c42fa |

#### `mag_precios_categoria` (27,565 行)

| 列名               | 类型 | 非空 | 主键 | 样本值                           |
| ------------------ | ---- | ---- | ---- | -------------------------------- |
| `categoría`        | TEXT | 否   | 否   | NOVILLOS Esp.Joven + 430         |
| `precios_mínimo`   | REAL | 否   | 否   | 1050.0                           |
| `precios_máximo`   | REAL | 否   | 否   | 1680.0                           |
| `precios_promedio` | REAL | 否   | 否   | 1463.727                         |
| `precios_mediana`  | REAL | 否   | 否   | 1500.0                           |
| `totales_cabezas`  | REAL | 否   | 否   | 812.0                            |
| `totales_importe`  | REAL | 否   | 否   | 581633800.0                      |
| `totales_kgs`      | REAL | 否   | 否   | 397365.0                         |
| `prom_kgs`         | REAL | 否   | 否   | 489.0                            |
| `fecha`            | TEXT | 否   | 否   | 2026-07-25                       |
| `row_hash`         | TEXT | 否   | 是   | 2fba8f3d23e44392d80655f9337f6b05 |

#### `mag_precios_ruca` (28,308 行)

| 列名               | 类型 | 非空 | 主键 | 样本值                           |
| ------------------ | ---- | ---- | ---- | -------------------------------- |
| `categoria`        | TEXT | 否   | 否   | NOVILLOS Mest.EyB 431/460        |
| `precios_mínimo`   | REAL | 否   | 否   | 1200.0                           |
| `precios_máximo`   | REAL | 否   | 否   | 1650.0                           |
| `precios_promedio` | REAL | 否   | 否   | 1518.936                         |
| `precios_mediana`  | REAL | 否   | 否   | 1500.0                           |
| `totales_cabezas`  | REAL | 否   | 否   | 337.0                            |
| `totales_importe`  | REAL | 否   | 否   | 229161850.0                      |
| `totales_kgs`      | REAL | 否   | 否   | 150870.0                         |
| `prom_kgs`         | REAL | 否   | 否   | 448.0                            |
| `fecha`            | TEXT | 否   | 否   | 2026-07-25                       |
| `row_hash`         | TEXT | 否   | 是   | 4137c997d40b2e9b44bbdf02fce576d1 |

#### `mag_resumen_precios` (4,813 行)

| 列名                                 | 类型 | 非空 | 主键 | 样本值                           |
| ------------------------------------ | ---- | ---- | ---- | -------------------------------- |
| `categoría`                          | TEXT | 否   | 否   | NOVILLOS                         |
| `categoría_raza`                     | TEXT | 否   | 否   | MESTIZO                          |
| `raza_cotas`                         | TEXT | 否   | 否   | 431/460                          |
| `cotas_p_r_e_c_i_o_s_máximo`         | REAL | 否   | 否   | 1670.0                           |
| `p_r_e_c_i_o_s_p_r_e_c_i_o_s_mínimo` | REAL | 否   | 否   | 1100.0                           |
| `p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom`   | REAL | 否   | 否   | 1470.341                         |
| `p_r_e_c_i_o_s_p_r_e_c_i_o_s_med`    | REAL | 否   | 否   | 1620.0                           |
| `p_r_e_c_i_o_s_total_cabezas`        | REAL | 否   | 否   | 100.0                            |
| `total_total_kgs`                    | REAL | 否   | 否   | 44270.0                          |
| `total_kgs_cab`                      | REAL | 否   | 否   | 443.0                            |
| `kgs_total_importe`                  | REAL | 否   | 否   | 65092000.0                       |
| `fecha`                              | TEXT | 否   | 否   | 2026-07-25                       |
| `row_hash`                           | TEXT | 否   | 是   | 0e39cab2a22993f92b0dbe5336071296 |

#### `mag_totales_cabezas` (1,223 行)

| 列名             | 类型 | 非空 | 主键 | 样本值                           |
| ---------------- | ---- | ---- | ---- | -------------------------------- |
| `fecha`          | TEXT | 否   | 否   | 2023-12-19                       |
| `cab_ingresadas` | REAL | 否   | 否   | 10012.0                          |
| `importe`        | REAL | 否   | 否   | 5211520225.0                     |
| `i_n_m_a_g`      | REAL | 否   | 否   | 1428.567                         |
| `row_hash`       | TEXT | 否   | 是   | a84c3bf4ba9dd34a2e392a4e6c31b0db |

#### `magyp_cattle_price` (89 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `id` | INT | 否 | 否 | 1 |
| `row_hash` | TEXT | 否 | 否 | 18f9d03b8fb9c6a6a84b960323c51068 |
| `period` | TEXT | 否 | 否 | 2019-01 |
| `year` | INT | 否 | 否 | 2019 |
| `month` | INT | 否 | 否 | 1 |
| `crawled_at` | TEXT | 否 | 否 | 2026-07-01 03:41:30 |
| `Mes/Año` | TEXT | 否 | 否 | 2019-01-01 00:00:00 |
| `TERNERO / Precio (KgVivo en Pesos)` | TEXT | 否 | 否 | 55.847 |
| `LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)` | TEXT | 否 | 否 | 54.4721662452373 |
| `NOVILLOS / Precio (KgVivo en Pesos)` | TEXT | 否 | 否 | 52.2782722488301 |
| `NOVILLOS / Precio (Kg Vivo en Dólares)` | TEXT | 否 | 否 | 1.36512995783295 |
| `MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]` | TEXT | 否 | 否 | 202.011159351145 |

#### `magyp_cattle_slaughter` (86 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `id` | INT | 否 | 否 | 1 |
| `row_hash` | TEXT | 否 | 否 | dbc60cd9613ae416e57786bade0fa2c3 |
| `period` | TEXT | 否 | 否 | 2019-04 |
| `year` | INT | 否 | 否 | 2019 |
| `month` | INT | 否 | 否 | 4 |
| `crawled_at` | TEXT | 否 | 否 | 2026-07-01 03:41:30 |
| `Mes/Año` | TEXT | 否 | 否 | 2019-04-01 00:00:00 |
| `TRANSFORMACIÓN / Faena Total País (Cabezas)` | TEXT | 否 | 否 | 1072583.5 |
| `TRANSFORMACIÓN / % Hembras` | TEXT | 否 | 否 | 52.2988653097871 |
| `TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)` | TEXT | 否 | 否 | 239.167418 |
| `TRANSFORMACIÓN / Peso promedio Res` | TEXT | 否 | 否 | 222.982563129118 |
| `CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas` | TEXT | 否 | 否 | 311869 |
| `CLASIFICACIÓN POR SEXO Y EDAD / Vacas` | TEXT | 否 | 否 | 249080 |
| `CLASIFICACIÓN POR SEXO Y EDAD / MEJ` | TEXT | 否 | 否 | 12388.25 |
| `CLASIFICACIÓN POR SEXO Y EDAD / Novillitos` | TEXT | 否 | 否 | 360434.25 |
| `CLASIFICACIÓN POR SEXO Y EDAD / Novillos` | TEXT | 否 | 否 | 121284.75 |
| `CLASIFICACIÓN POR SEXO Y EDAD / Toros` | TEXT | 否 | 否 | 17527.25 |

#### `magyp_industry_indicators` (437 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `id` | INT | 否 | 否 | 1 |
| `row_hash` | TEXT | 否 | 否 | 78e9fd32560ada85aa484af9d2fb8918 |
| `period` | TEXT | 否 | 否 | 1990-01 |
| `year` | INT | 否 | 否 | 1990 |
| `month` | INT | 否 | 否 | 1 |
| `crawled_at` | TEXT | 否 | 否 | 2026-07-01 03:41:30 |
| `Mes/Año` | TEXT | 否 | 否 | 1990-01-01 00:00:00 |
| `TRANSFORMACIÓN / Faena Total País (Cabezas)` | TEXT | 否 | 否 | 1088612 |
| `TRANSFORMACIÓN / % Hembras` | TEXT | 否 | 否 | 41.07 |
| `TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)` | TEXT | 否 | 否 | 245.860219 |
| `TRANSFORMACIÓN / Peso promedio Res` | TEXT | 否 | 否 | 225.847426815064 |
| `TERNERO 160-180 / Precio (KgVivo en Pesos)` | TEXT | 否 | 否 | NULL |
| `LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)` | TEXT | 否 | 否 | 775.361377559014 |
| `NOVILLOS / Precio (KgVivo en Pesos)` | TEXT | 否 | 否 | 805.46 |
| `NOVILLOS / Precio (Kg Vivo en Dólares)` | TEXT | 否 | 否 | 0.62 |
| `MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]` | TEXT | 否 | 否 | NULL |
| `MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)` | TEXT | 否 | 否 | 215.127969 |
| `MERCADO INTERNO / Consumo per Capita (Kg./Hab.)` | TEXT | 否 | 否 | 77.9780631954102 |

| `MERCADO INTERNO / PER CAPITA - PROMEDIO MOVIL [kg./hab./año]` | TEXT | 否 | 否 | NULL | | `EXPORTACION DE CARNE VACUNA / Volumen                 (en toneladas equivalentes  res con hueso)` | TEXT | 否 | 否 | 30732.25 | | `EXPORTACION DE CARNE VACUNA / Valor                        (en Miles de USD)` | TEXT | 否 | 否 | 53253.67257075 | | `EXPORTACION DE CARNE VACUNA / Precio (USD/toneladas res c/hueso)` | TEXT | 否 | 否 | 1732.827 |

#### `magyp_international_price` (139 行)

| 列名                        | 类型    | 非空 | 主键 | 样本值                           |
| --------------------------- | ------- | ---- | ---- | -------------------------------- |
| `id`                        | INTEGER | 否   | 是   | 1                                |
| `row_hash`                  | TEXT    | 否   | 否   | 05646acfb247af700d6599edad4846ad |
| `period`                    | TEXT    | 否   | 否   | 2015-01                          |
| `year`                      | INTEGER | 否   | 否   | 2015                             |
| `month`                     | INTEGER | 否   | 否   | 1                                |
| `crawled_at`                | TEXT    | 否   | 否   | 2026-07-06 16:41:11              |
| `Mes y año`                 | TEXT    | 否   | 否   | 2015-01-01 00:00:00              |
| `EE.UU / Novillo Choice`    | TEXT    | 否   | 否   | 3.63081196675412                 |
| `EE.UU / Vaquillona Choice` | TEXT    | 否   | 否   | 3.62177296677616                 |
| `Canadá / Novillo`          | TEXT    | 否   | 否   | 3.335                            |
| `Canadá / Vaquillona`       | TEXT    | 否   | 否   | 3.315                            |
| `Australia / Novillo (1)`   | TEXT    | 否   | 否   | 1.75650619945663                 |
| `Australia / Novillo (2)`   | TEXT    | 否   | 否   | 1.72836073425215                 |

#### `magyp_mercosur_price` (139 行)

| 列名                         | 类型    | 非空 | 主键 | 样本值                           |
| ---------------------------- | ------- | ---- | ---- | -------------------------------- |
| `id`                         | INTEGER | 否   | 是   | 1                                |
| `row_hash`                   | TEXT    | 否   | 否   | ab771be5c750c6917472906d73390d8c |
| `period`                     | TEXT    | 否   | 否   | 2015-01                          |
| `year`                       | INTEGER | 否   | 否   | 2015                             |
| `month`                      | INTEGER | 否   | 否   | 1                                |
| `crawled_at`                 | TEXT    | 否   | 否   | 2026-07-06 16:41:11              |
| `Mes y año`                  | TEXT    | 否   | 否   | 2015-01-01 00:00:00              |
| `Argentina`                  | TEXT    | 否   | 否   | 1.759                            |
| `Brasil - SP (San Pablo)`    | TEXT    | 否   | 否   | 1.7892380952381                  |
| `Brasil - MT (Rondonópolis)` | TEXT    | 否   | 否   | 1.692                            |
| `Brasil - MS (Três Lagoas)`  | TEXT    | 否   | 否   | 1.732                            |
| `Uruguay`                    | TEXT    | 否   | 否   | 1.858                            |
| `Paraguay`                   | TEXT    | 否   | 否   | 1.81254584367433                 |

#### `magyp_monthly_summary` (126 行)

| 列名           | 类型    | 非空 | 主键 | 样本值                           |
| -------------- | ------- | ---- | ---- | -------------------------------- |
| `id`           | INTEGER | 否   | 是   | 1                                |
| `row_hash`     | TEXT    | 否   | 否   | 6e18756c6cc3d758e84474f052b53ea5 |
| `period`       | TEXT    | 否   | 否   | 2016-01                          |
| `year`         | INTEGER | 否   | 否   | 2016                             |
| `month`        | INTEGER | 否   | 否   | 1                                |
| `crawled_at`   | TEXT    | 否   | 否   | 2026-07-06 16:41:10              |
| `Periodo`      | TEXT    | 否   | 否   | 2016                             |
| `Periodo_2_es` | TEXT    | 否   | 否   | Enero                            |
| `Periodo_2_zh` | TEXT    | 否   | 否   | 1月                              |
| `IGMAG`        | TEXT    | 否   | 否   | 21.279                           |
| `Novillos`     | TEXT    | 否   | 否   | 22.399                           |
| `Novillitos`   | TEXT    | 否   | 否   | 25.522                           |
| `Vacas`        | TEXT    | 否   | 否   | 13.905                           |
| `Vaquillonas`  | TEXT    | 否   | 否   | 23.035                           |
| `Terneros`     | TEXT    | 否   | 否   | 27.021                           |
| `Terneras`     | TEXT    | 否   | 否   | 26.243                           |
| `Toros`        | TEXT    | 否   | 否   | 15.499                           |
| `MEJ`          | TEXT    | 否   | 否   | 21.777                           |

</details>

### 📦 cattle_australia.db

- **数据源**: `australia`
- **表数**: 13

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `aus_export_price_idx` | 1,748 | 8 | measure, index, freq, period, value, unit, index_desc, row_hash |
| `aus_meat_prod_v2` | 30,778 | 8 | lstock_meat, state, tsest, freq, period, value, unit, row_hash |
| `aus_slaughter_v2` | 35,027 | 8 | lstock_slaught, state, tsest, freq, period, value, unit, row_hash |
| `fetch_state` | 8 | 6 | source, dataset, slice_key, completed, row_count, updated_at |
| `fetch_state_v1_backup` | 20 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `fetch_state_v2` | 28 | 8 | source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at |
| `indicators` | 19 | 4 | indicator_id, indicator_desc, species_id, indicator_units |
| `report4_saleyard_arrivals` | 2,700 | 6 | result_date, category_desc, state_id, saleyard_id, tranx_type_id, head_count |
| `report7_global_prices` | 42 | 7 | indicator_date, species_id, country_code, indicator_desc, indicator_units, indicator_value, currency_code |
| `report8_us_domestic` | 12 | 4 | indicator_name, indicator_date, indicator_units, indicator_value |
| `report9_us_import` | 3,445 | 4 | indicator_name, indicator_date, indicator_units, indicator_value |
| `reports_index` | 13 | 3 | name, endpoint, parameter |
| `saleyards` | 107 | 4 | saleyard_id, saleyard_desc, state_id, nrmr_desc |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `aus_export_price_idx` (1,748 行)

| 列名         | 类型 | 非空 | 主键 | 样本值                           |
| ------------ | ---- | ---- | ---- | -------------------------------- |
| `measure`    | TEXT | 否   | 否   | Index Number                     |
| `index`      | TEXT | 否   | 否   | Meat and edible meat offal       |
| `freq`       | TEXT | 否   | 否   | Quarterly                        |
| `period`     | TEXT | 否   | 否   | 1989-Q3                          |
| `value`      | REAL | 否   | 否   | 58.5                             |
| `unit`       | TEXT | 否   | 否   |                                  |
| `index_desc` | TEXT | 否   | 否   | Meat and edible meat offal       |
| `row_hash`   | TEXT | 否   | 是   | b577b44811fd944997a4eafe40db018d |

#### `aus_meat_prod_v2` (30,778 行)

| 列名          | 类型 | 非空 | 主键 | 样本值                           |
| ------------- | ---- | ---- | ---- | -------------------------------- |
| `lstock_meat` | TEXT | 否   | 否   | Chicken meat                     |
| `state`       | TEXT | 否   | 否   | New South Wales                  |
| `tsest`       | TEXT | 否   | 否   | Original                         |
| `freq`        | TEXT | 否   | 否   | Quarterly                        |
| `period`      | TEXT | 否   | 否   | 1965-Q3                          |
| `value`       | REAL | 否   | 否   | 5633.0                           |
| `unit`        | TEXT | 否   | 否   |                                  |
| `row_hash`    | TEXT | 否   | 是   | 2870c2d2bcbf1234ed0d3fda3e2eced9 |

#### `aus_slaughter_v2` (35,027 行)

| 列名             | 类型 | 非空 | 主键 | 样本值                           |
| ---------------- | ---- | ---- | ---- | -------------------------------- |
| `lstock_slaught` | TEXT | 否   | 否   | Bulls, bullocks and steers       |
| `state`          | TEXT | 否   | 否   | Northern Territory               |
| `tsest`          | TEXT | 否   | 否   | Original                         |
| `freq`           | TEXT | 否   | 否   | Quarterly                        |
| `period`         | TEXT | 否   | 否   | 1978-Q3                          |
| `value`          | REAL | 否   | 否   | 28.5                             |
| `unit`           | TEXT | 否   | 否   |                                  |
| `row_hash`       | TEXT | 否   | 是   | c986cecbfe7cac4fd08d6dcef6aea580 |

#### `fetch_state` (8 行)

| 列名         | 类型    | 非空 | 主键 | 样本值              |
| ------------ | ------- | ---- | ---- | ------------------- |
| `source`     | TEXT    | 否   | 是   | australia_abs       |
| `dataset`    | TEXT    | 否   | 是   | MERCH_EXP           |
| `slice_key`  | TEXT    | 否   | 是   | v1                  |
| `completed`  | INTEGER | 否   | 否   | 1                   |
| `row_count`  | INTEGER | 否   | 否   | 0                   |
| `updated_at` | TEXT    | 否   | 否   | 2026-07-24 12:28:00 |

#### `fetch_state_v1_backup` (20 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | abs_sdmx            |
| `dataset`        | TEXT    | 否   | 是   | LSTOCK_SLAUGHT      |
| `slice_key`      | TEXT    | 否   | 是   | v2                  |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 35027               |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-03 16:36:42 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

#### `fetch_state_v2` (28 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 是   | 是   | australia_mla       |
| `report_id`      | INTEGER | 是   | 是   | 1                   |
| `from_date`      | TEXT    | 否   | 是   | 2015-01-01          |
| `to_date`        | TEXT    | 否   | 是   | 2026-07-24          |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 1518                |
| `last_data_date` | TEXT    | 否   | 否   | 2026-06-01          |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-24 12:30:24 |

#### `indicators` (19 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                         |
| ----------------- | ---- | ---- | ---- | ------------------------------ |
| `indicator_id`    | REAL | 否   | 否   | 0.0                            |
| `indicator_desc`  | TEXT | 否   | 否   | Eastern Young Cattle Indicator |
| `species_id`      | TEXT | 否   | 否   | Cattle                         |
| `indicator_units` | TEXT | 否   | 否   | c/kg cwt                       |

#### `report4_saleyard_arrivals` (2,700 行)

| 列名            | 类型 | 非空 | 主键 | 样本值     |
| --------------- | ---- | ---- | ---- | ---------- |
| `result_date`   | TEXT | 否   | 否   | 2016-05-09 |
| `category_desc` | TEXT | 否   | 否   | Cattle     |
| `state_id`      | TEXT | 否   | 否   | SA         |
| `saleyard_id`   | TEXT | 否   | 否   | ADP        |
| `tranx_type_id` | TEXT | 否   | 否   | Prime      |
| `head_count`    | REAL | 否   | 否   | 202.0      |

#### `report7_global_prices` (42 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                          |
| ----------------- | ---- | ---- | ---- | ------------------------------- |
| `indicator_date`  | TEXT | 否   | 否   | 2026-07-11                      |
| `species_id`      | TEXT | 否   | 否   | Cattle                          |
| `country_code`    | TEXT | 否   | 否   | AUS                             |
| `indicator_desc`  | TEXT | 否   | 否   | National Feeder Steer Indicator |
| `indicator_units` | TEXT | 否   | 否   | c/kg lwt                        |
| `indicator_value` | TEXT | 否   | 否   | 543.77860000000000              |
| `currency_code`   | TEXT | 否   | 否   | AUD                             |

#### `report8_us_domestic` (12 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                  |
| ----------------- | ---- | ---- | ---- | ----------------------- |
| `indicator_name`  | TEXT | 否   | 否   | CME Feeder Cattle Index |
| `indicator_date`  | TEXT | 否   | 否   | 2026-07-16              |
| `indicator_units` | TEXT | 否   | 否   | US c/lb lwt             |
| `indicator_value` | TEXT | 否   | 否   | 364.03                  |

#### `report9_us_import` (3,445 行)

| 列名              | 类型 | 非空 | 主键 | 样本值          |
| ----------------- | ---- | ---- | ---- | --------------- |
| `indicator_name`  | TEXT | 否   | 否   | Cap Off Insides |
| `indicator_date`  | TEXT | 否   | 否   | 2020-07-02      |
| `indicator_units` | TEXT | 否   | 否   | US c/lb         |
| `indicator_value` | TEXT | 否   | 否   | 287.50          |

#### `reports_index` (13 行)

| 列名        | 类型 | 非空 | 主键 | 样本值      |
| ----------- | ---- | ---- | ---- | ----------- |
| `name`      | TEXT | 否   | 否   | Report list |
| `endpoint`  | TEXT | 否   | 否   | /report     |
| `parameter` | TEXT | 否   | 否   | NULL        |

#### `saleyards` (107 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                          |
| --------------- | ---- | ---- | ---- | ------------------------------- |
| `saleyard_id`   | TEXT | 否   | 否   | ADP                             |
| `saleyard_desc` | TEXT | 否   | 否   | SA Livestock Exchange           |
| `state_id`      | TEXT | 否   | 否   | SA                              |
| `nrmr_desc`     | TEXT | 否   | 否   | Adelaide and Mount Lofty Ranges |

</details>

### 📦 cattle_brazil.db

- **数据源**: `brazil`
- **表数**: 16

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `b3_bgi_futures` | 11,954 | 12 | id, refdate, symbol, open, high, low, close, volume, traded_contracts, open_interest, settlement_price, previous_settlement |
| `cepea_precos` | 35,500 | 8 | id, indicador, data, brl_arroba, usd_arroba, brl_cabeca, peso_kg, scraped_at |
| `fetch_state` | 2,429 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `ibge_slaughter_monthly` | 702 | 10 | id, crawled_at, row_hash, territory, period, variable, herd_type, inspection_type, value, unit |
| `ibge_slaughter_state` | 17,466 | 11 | id, crawled_at, row_hash, uf, variavel, trimestre, tipo_rebanho, tipo_inspecao, referencia_temporal, unidade, valor |
| `ipea_abate12_abpebo12` | 615 | 2 | refdate, value |
| `ipea_abate12_abpebv12` | 615 | 2 | refdate, value |
| `ipea_abate12_abpeno12` | 351 | 2 | refdate, value |
| `ipea_abate12_abpeva12` | 615 | 2 | refdate, value |
| `ipea_abate12_abqubo12` | 615 | 2 | refdate, value |
| `ipea_abate12_abqubv12` | 615 | 2 | refdate, value |
| `ipea_abate12_abquno12` | 351 | 2 | refdate, value |
| `ipea_abate12_abquva12` | 615 | 2 | refdate, value |
| `ipea_deral12_prbgo12` | 437 | 2 | refdate, value |
| `ipea_ifs12_beefb12` | 833 | 2 | refdate, value |
| `secex_trade` | 183,665 | 17 | ncm, hs6, state_es, transport_es, customs_office_es, country_es, flow_es, flow_zh, year, month, period, value_usd, weight_kg, qty_stat, freight_usd, insurance_usd, row_hash |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `b3_bgi_futures` (11,954 行)

| 列名                  | 类型    | 非空 | 主键 | 样本值     |
| --------------------- | ------- | ---- | ---- | ---------- |
| `id`                  | INTEGER | 否   | 是   | 92         |
| `refdate`             | TEXT    | 是   | 否   | 2022-01-03 |
| `symbol`              | TEXT    | 是   | 否   | BGIQ22     |
| `open`                | REAL    | 否   | 否   | NULL       |
| `high`                | REAL    | 否   | 否   | NULL       |
| `low`                 | REAL    | 否   | 否   | NULL       |
| `close`               | REAL    | 否   | 否   | NULL       |
| `volume`              | REAL    | 否   | 否   | NULL       |
| `traded_contracts`    | INTEGER | 否   | 否   | NULL       |
| `open_interest`       | INTEGER | 否   | 否   | NULL       |
| `settlement_price`    | REAL    | 否   | 否   | 320.15     |
| `previous_settlement` | REAL    | 否   | 否   | 320.15     |

#### `cepea_precos` (35,500 行)

| 列名         | 类型    | 非空 | 主键 | 样本值              |
| ------------ | ------- | ---- | ---- | ------------------- |
| `id`         | INTEGER | 否   | 是   | 1                   |
| `indicador`  | TEXT    | 是   | 否   | Bezerro MS Peso     |
| `data`       | TEXT    | 是   | 否   | 2000-02-21          |
| `brl_arroba` | REAL    | 否   | 否   | NULL                |
| `usd_arroba` | REAL    | 否   | 否   | NULL                |
| `brl_cabeca` | REAL    | 否   | 否   | NULL                |
| `peso_kg`    | REAL    | 否   | 否   | 156.0               |
| `scraped_at` | TEXT    | 是   | 否   | 2026-07-04 17:20:35 |

#### `fetch_state` (2,429 行)

| 列名             | 类型    | 非空 | 主键 | 样本值               |
| ---------------- | ------- | ---- | ---- | -------------------- |
| `source`         | TEXT    | 否   | 是   | brazil_external      |
| `dataset`        | TEXT    | 否   | 是   | ibge_slaughter_state |
| `slice_key`      | TEXT    | 否   | 是   | full                 |
| `completed`      | INTEGER | 否   | 否   | 1                    |
| `row_count`      | INTEGER | 否   | 否   | 17466                |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-07 02:53:59  |
| `last_data_date` | TEXT    | 否   | 否   |                      |

#### `ibge_slaughter_monthly` (702 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                     |
| ----------------- | ---- | ---- | ---- | -------------------------- |
| `id`              | INT  | 否   | 否   | 1                          |
| `crawled_at`      | TEXT | 否   | 否   | 2026-07-04T13:35:13.453270 |
| `row_hash`        | TEXT | 否   | 否   | af21bb60f9952964           |
| `territory`       | TEXT | 否   | 否   | Brasil                     |
| `period`          | TEXT | 否   | 否   | 1º trimestre 1997          |
| `variable`        | TEXT | 否   | 否   | Número de informantes      |
| `herd_type`       | TEXT | 否   | 否   | Total                      |
| `inspection_type` | TEXT | 否   | 否   | Total do trimestre         |
| `value`           | REAL | 否   | 否   | 469.0                      |
| `unit`            | TEXT | 否   | 否   | Unidades                   |

#### `ibge_slaughter_state` (17,466 行)

| 列名                  | 类型    | 非空 | 主键 | 样本值                     |
| --------------------- | ------- | ---- | ---- | -------------------------- |
| `id`                  | INTEGER | 否   | 是   | 1                          |
| `crawled_at`          | TEXT    | 否   | 否   | 2026-07-04T13:35:13.453270 |
| `row_hash`            | TEXT    | 否   | 否   | 1c6011b3c2c7043e           |
| `uf`                  | TEXT    | 否   | 否   | Rondônia                   |
| `variavel`            | TEXT    | 否   | 否   | Número de informantes      |
| `trimestre`           | TEXT    | 否   | 否   | 1º trimestre 1997          |
| `tipo_rebanho`        | TEXT    | 否   | 否   | Total                      |
| `tipo_inspecao`       | TEXT    | 否   | 否   | Total                      |
| `referencia_temporal` | TEXT    | 否   | 否   | Total do trimestre         |
| `unidade`             | TEXT    | 否   | 否   | Unidades                   |
| `valor`               | REAL    | 否   | 否   | 2.0                        |

#### `ipea_abate12_abpebo12` (615 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1975-01-01 |
| `value`   | REAL | 否   | 否   | 109.136    |

#### `ipea_abate12_abpebv12` (615 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1975-01-01 |
| `value`   | REAL | 否   | 否   | 139.922    |

#### `ipea_abate12_abpeno12` (351 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1997-01-01 |
| `value`   | REAL | 否   | 否   | 48.270399  |

#### `ipea_abate12_abpeva12` (615 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1975-01-01 |
| `value`   | REAL | 否   | 否   | 30.244     |

#### `ipea_abate12_abqubo12` (615 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1975-01-01 |
| `value`   | REAL | 否   | 否   | 479.487    |

#### `ipea_abate12_abqubv12` (615 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1975-01-01 |
| `value`   | REAL | 否   | 否   | 664.191    |

#### `ipea_abate12_abquno12` (351 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1997-01-01 |
| `value`   | REAL | 否   | 否   | 210.406    |

#### `ipea_abate12_abquva12` (615 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1975-01-01 |
| `value`   | REAL | 否   | 否   | 177.084    |

#### `ipea_deral12_prbgo12` (437 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1990-01-01 |
| `value`   | REAL | 否   | 否   | 0.00015196 |

#### `ipea_ifs12_beefb12` (833 行)

| 列名      | 类型 | 非空 | 主键 | 样本值     |
| --------- | ---- | ---- | ---- | ---------- |
| `refdate` | TEXT | 否   | 是   | 1957-01-01 |
| `value`   | REAL | 否   | 否   | 26.8       |

#### `secex_trade` (183,665 行)

| 列名                | 类型    | 非空 | 主键 | 样本值                           |
| ------------------- | ------- | ---- | ---- | -------------------------------- |
| `ncm`               | TEXT    | 否   | 否   | 01022110                         |
| `hs6`               | TEXT    | 否   | 否   | 010221                           |
| `state_es`          | TEXT    | 否   | 否   | Mato Grosso do Sul               |
| `transport_es`      | TEXT    | 否   | 否   | RODOVIARIA                       |
| `customs_office_es` | TEXT    | 否   | 否   | 0147800 - ALF - PONTA PORÃ       |
| `country_es`        | TEXT    | 否   | 否   | Paraguai                         |
| `flow_es`           | TEXT    | 否   | 否   | export                           |
| `flow_zh`           | TEXT    | 否   | 否   | 出口                             |
| `year`              | INTEGER | 否   | 否   | 2018                             |
| `month`             | INTEGER | 否   | 否   | 1                                |
| `period`            | TEXT    | 否   | 否   | 2018-01                          |
| `value_usd`         | REAL    | 否   | 否   | 2403.0                           |
| `weight_kg`         | REAL    | 否   | 否   | 1028.0                           |
| `qty_stat`          | REAL    | 否   | 否   | 2.0                              |
| `freight_usd`       | REAL    | 否   | 否   | NULL                             |
| `insurance_usd`     | REAL    | 否   | 否   | NULL                             |
| `row_hash`          | TEXT    | 否   | 否   | 87d53a07d44d25184f611e28f4ed764c |

</details>

### 📦 cattle_canada.db

- **数据源**: `canada`
- **表数**: 12

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `canada_federal_slaughter_monthly` | 2,130 | 6 | id, month, commodity_en, category_en, head_count, week_count |
| `canada_federal_slaughter_weekly` | 9,240 | 7 | id, end_dt, commodity_en, commodity_fr, category_en, category_fr, head_count |
| `fetch_state` | 12 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `statcan_cattle_inventory` | 23,645 | 16 | REF_DATE, GEO, DGUID, Livestock, Survey_date, Farm_type, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_cattle_supply_disp` | 1,456 | 15 | REF_DATE, GEO, DGUID, Supply_and_disposition_of_cattle, Survey_date, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_crop_acreage` | 4,041 | 15 | REF_DATE, GEO, DGUID, Harvest_disposition, Type_of_crop, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_farm_product_prices` | 30,961 | 14 | REF_DATE, GEO, DGUID, Farm_products, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_hog_carcass_grades` | 333 | 15 | REF_DATE, GEO, DGUID, Livestock, Survey_date, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_hog_stats` | 5,291 | 15 | REF_DATE, GEO, DGUID, Livestock, Survey_date, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_livestock_value_per_head` | 880 | 14 | REF_DATE, GEO, DGUID, Livestock, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_seed_crush` | 108 | 15 | REF_DATE, GEO, DGUID, Process, Commodity, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |
| `statcan_sheep_supply_disp` | 399 | 15 | REF_DATE, GEO, DGUID, Livestock, Survey_date, UOM, UOM_ID, SCALAR_FACTOR, SCALAR_ID, STATUS, SYMBOL, TERMINATED, DECIMALS, value, row_hash |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `canada_federal_slaughter_monthly` (2,130 行)

| 列名           | 类型    | 非空 | 主键 | 样本值  |
| -------------- | ------- | ---- | ---- | ------- |
| `id`           | INTEGER | 否   | 是   | 2131    |
| `month`        | TEXT    | 是   | 否   | 1997-01 |
| `commodity_en` | TEXT    | 是   | 否   | Calves  |
| `category_en`  | TEXT    | 是   | 否   | Female  |
| `head_count`   | INTEGER | 是   | 否   | 3838    |
| `week_count`   | INTEGER | 否   | 否   | 4       |

#### `canada_federal_slaughter_weekly` (9,240 行)

| 列名           | 类型    | 非空 | 主键 | 样本值     |
| -------------- | ------- | ---- | ---- | ---------- |
| `id`           | INTEGER | 否   | 是   | 1          |
| `end_dt`       | TEXT    | 是   | 否   | 1997-01-04 |
| `commodity_en` | TEXT    | 是   | 否   | Calves     |
| `commodity_fr` | TEXT    | 否   | 否   | Veaux      |
| `category_en`  | TEXT    | 是   | 否   | Female     |
| `category_fr`  | TEXT    | 否   | 否   | Femelle    |
| `head_count`   | INTEGER | 是   | 否   | 609        |

#### `fetch_state` (12 行)

| 列名             | 类型    | 非空 | 主键 | 样本值                 |
| ---------------- | ------- | ---- | ---- | ---------------------- |
| `source`         | TEXT    | 否   | 是   | canada                 |
| `dataset`        | TEXT    | 否   | 是   | statcan_greenhouse_ops |
| `slice_key`      | TEXT    | 否   | 是   | 32100150               |
| `completed`      | INTEGER | 否   | 否   | 1                      |
| `row_count`      | INTEGER | 否   | 否   | 2280                   |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-07 02:53:59    |
| `last_data_date` | TEXT    | 否   | 否   |                        |

#### `statcan_cattle_inventory` (23,645 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`      | TEXT | 否   | 否   | 1931                             |
| `GEO`           | TEXT | 否   | 否   | Canada                           |
| `DGUID`         | TEXT | 否   | 否   | NULL                             |
| `Livestock`     | TEXT | 否   | 否   | Total cattle                     |
| `Survey_date`   | TEXT | 否   | 否   | At July 1                        |
| `Farm_type`     | TEXT | 否   | 否   | On all cattle operations         |
| `UOM`           | TEXT | 否   | 否   | Head                             |
| `UOM_ID`        | TEXT | 否   | 否   | 148                              |
| `SCALAR_FACTOR` | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`     | TEXT | 否   | 否   | 3                                |
| `STATUS`        | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`        | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`    | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`      | TEXT | 否   | 否   | NULL                             |
| `value`         | REAL | 否   | 否   | 7973200.0                        |
| `row_hash`      | TEXT | 否   | 否   | c9e8ad48e4baaa0289f48df0d1a26623 |

#### `statcan_cattle_supply_disp` (1,456 行)

| 列名                               | 类型 | 非空 | 主键 | 样本值                           |
| ---------------------------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`                         | TEXT | 否   | 否   | 2000                             |
| `GEO`                              | TEXT | 否   | 否   | Canada                           |
| `DGUID`                            | TEXT | 否   | 否   | NULL                             |
| `Supply_and_disposition_of_cattle` | TEXT | 否   | 否   | Total supply of cattle           |
| `Survey_date`                      | TEXT | 否   | 否   | January to June                  |
| `UOM`                              | TEXT | 否   | 否   | Head                             |
| `UOM_ID`                           | TEXT | 否   | 否   | 148                              |
| `SCALAR_FACTOR`                    | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`                        | TEXT | 否   | 否   | 3                                |
| `STATUS`                           | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`                           | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`                       | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`                         | TEXT | 否   | 否   | NULL                             |
| `value`                            | REAL | 否   | 否   | 18466300.0                       |
| `row_hash`                         | TEXT | 否   | 否   | 892cebaa53b118500978f177997a5457 |

#### `statcan_crop_acreage` (4,041 行)

| 列名                  | 类型 | 非空 | 主键 | 样本值                           |
| --------------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`            | TEXT | 否   | 否   | 2000                             |
| `GEO`                 | TEXT | 否   | 否   | Quebec                           |
| `DGUID`               | TEXT | 否   | 否   | NULL                             |
| `Harvest_disposition` | TEXT | 否   | 否   | Seeded area (acres)              |
| `Type_of_crop`        | TEXT | 否   | 否   | Total corn for grain             |
| `UOM`                 | TEXT | 否   | 否   | Acres                            |
| `UOM_ID`              | TEXT | 否   | 否   | 28                               |
| `SCALAR_FACTOR`       | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`           | TEXT | 否   | 否   | 0                                |
| `STATUS`              | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`              | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`          | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`            | TEXT | 否   | 否   | NULL                             |
| `value`               | REAL | 否   | 否   | 1015600.0                        |
| `row_hash`            | TEXT | 否   | 是   | 73bdc3ad195ac4acdb434713d7377c3a |

#### `statcan_farm_product_prices` (30,961 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`      | TEXT | 否   | 否   | 1985-01                          |
| `GEO`           | TEXT | 否   | 否   | Newfoundland and Labrador        |
| `DGUID`         | TEXT | 否   | 否   | NULL                             |
| `Farm_products` | TEXT | 否   | 否   | Cattle for slaughter [11111111]  |
| `UOM`           | TEXT | 否   | 否   | Dollars per hundredweight        |
| `UOM_ID`        | TEXT | 否   | 否   | 108                              |
| `SCALAR_FACTOR` | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`     | TEXT | 否   | 否   | 0                                |
| `STATUS`        | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`        | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`    | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`      | TEXT | 否   | 否   | NULL                             |
| `value`         | REAL | 否   | 否   | 68.74                            |
| `row_hash`      | TEXT | 否   | 否   | 7acdc722e8052307f77679656e907e8f |

#### `statcan_hog_carcass_grades` (333 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`      | TEXT | 否   | 否   | 2008                             |
| `GEO`           | TEXT | 否   | 否   | United States and Canada         |
| `DGUID`         | TEXT | 否   | 否   | NULL                             |
| `Livestock`     | TEXT | 否   | 否   | All hogs and pigs                |
| `Survey_date`   | TEXT | 否   | 否   | At January 1                     |
| `UOM`           | TEXT | 否   | 否   | Head                             |
| `UOM_ID`        | TEXT | 否   | 否   | 148                              |
| `SCALAR_FACTOR` | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`     | TEXT | 否   | 否   | 3                                |
| `STATUS`        | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`        | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`    | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`      | TEXT | 否   | 否   | NULL                             |
| `value`         | REAL | 否   | 否   | 82257000.0                       |
| `row_hash`      | TEXT | 否   | 否   | 2412abc238ad4ca19647c7af7c8c1908 |

#### `statcan_hog_stats` (5,291 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`      | TEXT | 否   | 否   | 2008                             |
| `GEO`           | TEXT | 否   | 否   | Canada                           |
| `DGUID`         | TEXT | 否   | 否   | NULL                             |
| `Livestock`     | TEXT | 否   | 否   | Hogs, total                      |
| `Survey_date`   | TEXT | 否   | 否   | At January 1                     |
| `UOM`           | TEXT | 否   | 否   | Head                             |
| `UOM_ID`        | TEXT | 否   | 否   | 148                              |
| `SCALAR_FACTOR` | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`     | TEXT | 否   | 否   | 3                                |
| `STATUS`        | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`        | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`    | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`      | TEXT | 否   | 否   | NULL                             |
| `value`         | REAL | 否   | 否   | 14080000.0                       |
| `row_hash`      | TEXT | 否   | 否   | a6d4253baf674c968769e90fb43276fb |

#### `statcan_livestock_value_per_head` (880 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`      | TEXT | 否   | 否   | 1986                             |
| `GEO`           | TEXT | 否   | 否   | Canada                           |
| `DGUID`         | TEXT | 否   | 否   | NULL                             |
| `Livestock`     | TEXT | 否   | 否   | Total cattle (excluding calves)  |
| `UOM`           | TEXT | 否   | 否   | Dollars                          |
| `UOM_ID`        | TEXT | 否   | 否   | 81                               |
| `SCALAR_FACTOR` | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`     | TEXT | 否   | 否   | 0                                |
| `STATUS`        | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`        | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`    | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`      | TEXT | 否   | 否   | NULL                             |
| `value`         | REAL | 否   | 否   | 786.0                            |
| `row_hash`      | TEXT | 否   | 否   | 40da34ddad2c538c19f752154ea3e536 |

#### `statcan_seed_crush` (108 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`      | TEXT | 否   | 否   | 2017                             |
| `GEO`           | TEXT | 否   | 否   | Canada                           |
| `DGUID`         | TEXT | 否   | 否   | NULL                             |
| `Process`       | TEXT | 否   | 否   | Seed crushed                     |
| `Commodity`     | TEXT | 否   | 否   | Canola                           |
| `UOM`           | TEXT | 否   | 否   | Tonnes                           |
| `UOM_ID`        | TEXT | 否   | 否   | 287                              |
| `SCALAR_FACTOR` | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`     | TEXT | 否   | 否   | 0                                |
| `STATUS`        | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`        | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`    | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`      | TEXT | 否   | 否   | NULL                             |
| `value`         | REAL | 否   | 否   | 9179440.0                        |
| `row_hash`      | TEXT | 否   | 是   | 46e4ad5ad20440c30f9c363ea00bbd00 |

#### `statcan_sheep_supply_disp` (399 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `REF_DATE`      | TEXT | 否   | 否   | 2000                             |
| `GEO`           | TEXT | 否   | 否   | United States                    |
| `DGUID`         | TEXT | 否   | 否   | NULL                             |
| `Livestock`     | TEXT | 否   | 否   | All sheep and lambs              |
| `Survey_date`   | TEXT | 否   | 否   | At January 1                     |
| `UOM`           | TEXT | 否   | 否   | Head                             |
| `UOM_ID`        | TEXT | 否   | 否   | 148                              |
| `SCALAR_FACTOR` | TEXT | 否   | 否   | units                            |
| `SCALAR_ID`     | TEXT | 否   | 否   | 3                                |
| `STATUS`        | TEXT | 否   | 否   | NULL                             |
| `SYMBOL`        | TEXT | 否   | 否   | NULL                             |
| `TERMINATED`    | TEXT | 否   | 否   | NULL                             |
| `DECIMALS`      | TEXT | 否   | 否   | NULL                             |
| `value`         | REAL | 否   | 否   | 7036000.0                        |
| `row_hash`      | TEXT | 否   | 否   | cc7294fd63f1c62b28f6e6b9fbeabd46 |

</details>

### 📦 cattle_climate.db

- **数据源**: `climate`, `grain_futures`, `pasture_weather`, `pasture_pdsi`, `pasture_spei`, `pasture_ndvi`, `wasde`, `gee_ndvi`, `grace`, `pasture_weather_125`, `wb_pink_sheet`
- **表数**: 39

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 6 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `amo` | 2,070 | 4 | id, year, month, value |
| `ao_aao` | 918 | 5 | id, year, month, ao, aao |
| `atl_sst` | 534 | 9 | id, year, month, natl_anom, natl, satl_anom, satl, trop_anom, trop |
| `ea_wr` | 918 | 4 | id, year, month, value |
| `fetch_state` | 31 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `gee_ndvi` | 14,688 | 11 | id, region, date, ndvi, evi, soil_moisture, evapotranspiration, temperature, precipitation, ndvi_anomaly, source |
| `grace_tws` | 4,472 | 6 | id, region, date, tws_anomaly_cm, uncertainty_cm, source |
| `grain_futures` | 18,059 | 9 | id, date, symbol, symbol_name, open, high, low, close, volume |
| `iod` | 918 | 6 | id, year, month, value, \_wtio, \_setio |
| `iod_weekly` | 936 | 7 | id, year, month, day, week_start, week_end, value |
| `mei` | 570 | 4 | id, year, month, value |
| `mjo_vp200` | 3,538 | 14 | id, year, month, day, idx20e, idx70e, idx80e, idx100e, idx120e, idx140e, idx160e, idx120w, idx40w, idx10w |
| `nao` | 918 | 4 | id, year, month, value |
| `nasa_gistemp` | 56,403 | 16 | id, year, jan, feb, mar, apr, may, jun, jul, aug, sep, oct, nov, dec, annual_jd, annual_dn |
| `nino34_bom` | 918 | 4 | id, year, month, value |
| `nino_sst` | 534 | 11 | id, year, month, nino12_anom, nino12, nino3_anom, nino3, nino34_anom, nino34, nino4_anom, nino4 |
| `nino_weekly` | 2,340 | 12 | id, year, month, day, nino12, nino12_anom, nino3, nino3_anom, nino34, nino34_anom, nino4, nino4_anom |
| `olr` | 615 | 4 | id, year, month, value |
| `omi_daily` | 12,959 | 7 | id, year, month, day, omi1, omi2, amplitude |
| `oni` | 917 | 5 | id, season, year, total, anom |
| `pac_warmpool` | 930 | 4 | id, year, month, value |
| `pasture_drought_index` | 4,472 | 7 | id, region, year, month, precip_anomaly, temp_anomaly, drought_score |
| `pasture_ndvi` | 4,320 | 7 | id, region, year, month, soil_moisture, evapotranspiration, temp |
| `pasture_spei` | 4,472 | 7 | id, region, year, month, spei, pet, water_balance |
| `pasture_weather_125` | 68,689 | 14 | id, point_id, region, lat, lon, date, temp_mean, temp_max, temp_min, precip_sum, humidity_mean, wind_speed, thi, source |
| `pasture_weather_daily` | 136,112 | 6 | id, region, date, temp_mean, precip_sum, humidity_mean |
| `pasture_weather_monthly` | 4,472 | 8 | id, region, year, month, temp_mean, precip_sum, humidity_mean, thi_days_gt72 |
| `pdo` | 2,070 | 4 | id, year, month, value |
| `qbo` | 937 | 5 | id, year, month, qbo_30, qbo_50 |
| `roni` | 917 | 4 | id, season, year, anom |
| `soi` | 906 | 5 | id, year, month, soi, soi_3m |
| `teleconn` | 918 | 6 | id, year, month, pna, wp, epnp |
| `tna_tsa` | 941 | 5 | id, year, month, tna, tsa |
| `tni` | 939 | 4 | id, year, month, value |
| `us_pdsi_state` | 23,670 | 6 | id, state_code, state_name, year, month, pdsi |
| `wasde_data` | 30,888 | 7 | id, date, commodity, region, metric, value, unit |
| `wb_pink_sheet` | 4,596 | 7 | id, date, commodity_code, commodity_name, value, unit, inserted_at |
| `whwp` | 941 | 4 | id, year, month, value |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (6 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2026-07-31          |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-07-31 18:51:40 |
| `last_date`     | TEXT    | 否   | 否   | 68689               |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | pasture_weather_125 |
| `updated_at`    | TEXT    | 是   | 否   | 2026-07-31 18:51:40 |

#### `amo` (2,070 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 2006   |
| `year`  | REAL    | 否   | 否   | 1854.0 |
| `month` | REAL    | 否   | 否   | 1.0    |
| `value` | REAL    | 否   | 否   | 0.28   |

#### `ao_aao` (918 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 2773   |
| `year`  | INTEGER | 否   | 否   | 1950   |
| `month` | INTEGER | 否   | 否   | 1      |
| `ao`    | REAL    | 否   | 否   | -0.06  |
| `aao`   | REAL    | 否   | 否   | 0.0    |

#### `atl_sst` (534 行)

| 列名        | 类型    | 非空 | 主键 | 样本值 |
| ----------- | ------- | ---- | ---- | ------ |
| `id`        | INTEGER | 否   | 是   | 1600   |
| `year`      | INTEGER | 否   | 否   | 1982   |
| `month`     | INTEGER | 否   | 否   | 1      |
| `natl_anom` | REAL    | 否   | 否   | 25.67  |
| `natl`      | REAL    | 否   | 否   | -0.33  |
| `satl_anom` | REAL    | 否   | 否   | 25.26  |
| `satl`      | REAL    | 否   | 否   | -0.34  |
| `trop_anom` | REAL    | 否   | 否   | 27.38  |
| `trop`      | REAL    | 否   | 否   | -0.2   |

#### `ea_wr` (918 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 1921   |
| `year`  | INTEGER | 否   | 否   | 1950   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | 2.29   |

#### `fetch_state` (31 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | climate             |
| `dataset`        | TEXT    | 否   | 是   | nino_weekly         |
| `slice_key`      | TEXT    | 否   | 是   | latest              |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 0                   |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-07 04:24:09 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

#### `gee_ndvi` (14,688 行)

| 列名                 | 类型    | 非空 | 主键 | 样本值         |
| -------------------- | ------- | ---- | ---- | -------------- |
| `id`                 | INTEGER | 否   | 是   | 1              |
| `region`             | TEXT    | 是   | 否   | brazil_cerrado |
| `date`               | TEXT    | 是   | 否   | 2021-07-19     |
| `ndvi`               | REAL    | 否   | 否   | 0.58           |
| `evi`                | REAL    | 否   | 否   | 0.493          |
| `soil_moisture`      | REAL    | 否   | 否   | 0.58           |
| `evapotranspiration` | REAL    | 否   | 否   | NULL           |
| `temperature`        | REAL    | 否   | 否   | 25.17          |
| `precipitation`      | REAL    | 否   | 否   | 0.12           |
| `ndvi_anomaly`       | REAL    | 否   | 否   | NULL           |
| `source`             | TEXT    | 否   | 否   | NASA_POWER     |

#### `grace_tws` (4,472 行)

| 列名             | 类型    | 非空 | 主键 | 样本值         |
| ---------------- | ------- | ---- | ---- | -------------- |
| `id`             | INTEGER | 否   | 是   | 1              |
| `region`         | TEXT    | 是   | 否   | brazil_cerrado |
| `date`           | TEXT    | 是   | 否   | 1980-01-01     |
| `tws_anomaly_cm` | REAL    | 否   | 否   | -2.3334        |
| `uncertainty_cm` | REAL    | 否   | 否   | NULL           |
| `source`         | TEXT    | 否   | 否   | SPEI_SIMULATED |

#### `grain_futures` (18,059 行)

| 列名          | 类型    | 非空 | 主键 | 样本值           |
| ------------- | ------- | ---- | ---- | ---------------- |
| `id`          | INTEGER | 否   | 是   | 1                |
| `date`        | TEXT    | 是   | 否   | 2020-01-02       |
| `symbol`      | TEXT    | 是   | 否   | ZC=F             |
| `symbol_name` | TEXT    | 否   | 否   | CBOT玉米连续合约 |
| `open`        | REAL    | 否   | 否   | 387.75           |
| `high`        | REAL    | 否   | 否   | 392.0            |
| `low`         | REAL    | 否   | 否   | 387.25           |
| `close`       | REAL    | 否   | 否   | 391.5            |
| `volume`      | REAL    | 否   | 否   | 103987.0         |

#### `iod` (918 行)

| 列名     | 类型    | 非空 | 主键 | 样本值 |
| -------- | ------- | ---- | ---- | ------ |
| `id`     | INTEGER | 否   | 是   | 9321   |
| `year`   | INTEGER | 否   | 否   | 1950   |
| `month`  | INTEGER | 否   | 否   | 1      |
| `value`  | REAL    | 否   | 否   | 0.08   |
| `_wtio`  | REAL    | 否   | 否   | -0.85  |
| `_setio` | REAL    | 否   | 否   | -0.93  |

#### `iod_weekly` (936 行)

| 列名         | 类型    | 非空 | 主键 | 样本值   |
| ------------ | ------- | ---- | ---- | -------- |
| `id`         | INTEGER | 否   | 是   | 1        |
| `year`       | REAL    | 否   | 否   | 2008.0   |
| `month`      | REAL    | 否   | 否   | 8.0      |
| `day`        | REAL    | 否   | 否   | 3.0      |
| `week_start` | TEXT    | 否   | 否   | 20080728 |
| `week_end`   | TEXT    | 否   | 否   | 20080803 |
| `value`      | REAL    | 否   | 否   | 0.01     |

#### `mei` (570 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 1708   |
| `year`  | INTEGER | 否   | 否   | 1979   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | 0.46   |

#### `mjo_vp200` (3,538 行)

| 列名      | 类型    | 非空 | 主键 | 样本值 |
| --------- | ------- | ---- | ---- | ------ |
| `id`      | INTEGER | 否   | 是   | 7065   |
| `year`    | INTEGER | 否   | 否   | 1978   |
| `month`   | INTEGER | 否   | 否   | 1      |
| `day`     | INTEGER | 否   | 否   | 3      |
| `idx20e`  | REAL    | 否   | 否   | 0.38   |
| `idx70e`  | REAL    | 否   | 否   | 1.01   |
| `idx80e`  | REAL    | 否   | 否   | 1.28   |
| `idx100e` | REAL    | 否   | 否   | 0.73   |
| `idx120e` | REAL    | 否   | 否   | 0.54   |
| `idx140e` | REAL    | 否   | 否   | -0.16  |
| `idx160e` | REAL    | 否   | 否   | -0.77  |
| `idx120w` | REAL    | 否   | 否   | -1.22  |
| `idx40w`  | REAL    | 否   | 否   | -1.09  |
| `idx10w`  | REAL    | 否   | 否   | -0.34  |

#### `nao` (918 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 2869   |
| `year`  | INTEGER | 否   | 否   | 1950   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | 0.92   |

#### `nasa_gistemp` (56,403 行)

| 列名        | 类型    | 非空 | 主键 | 样本值 |
| ----------- | ------- | ---- | ---- | ------ |
| `id`        | INTEGER | 否   | 是   | 1      |
| `year`      | INTEGER | 否   | 否   | 1880   |
| `jan`       | REAL    | 否   | 否   | -0.19  |
| `feb`       | REAL    | 否   | 否   | -0.25  |
| `mar`       | REAL    | 否   | 否   | -0.1   |
| `apr`       | REAL    | 否   | 否   | -0.17  |
| `may`       | REAL    | 否   | 否   | -0.1   |
| `jun`       | REAL    | 否   | 否   | -0.22  |
| `jul`       | REAL    | 否   | 否   | -0.19  |
| `aug`       | REAL    | 否   | 否   | -0.11  |
| `sep`       | REAL    | 否   | 否   | -0.15  |
| `oct`       | REAL    | 否   | 否   | -0.24  |
| `nov`       | REAL    | 否   | 否   | -0.23  |
| `dec`       | REAL    | 否   | 否   | -0.19  |
| `annual_jd` | REAL    | 否   | 否   | -0.18  |
| `annual_dn` | REAL    | 否   | 否   | NULL   |

#### `nino34_bom` (918 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 1      |
| `year`  | INTEGER | 是   | 否   | 1950   |
| `month` | INTEGER | 是   | 否   | 1      |
| `value` | REAL    | 否   | 否   | 24.55  |

#### `nino_sst` (534 行)

| 列名          | 类型    | 非空 | 主键 | 样本值 |
| ------------- | ------- | ---- | ---- | ------ |
| `id`          | INTEGER | 否   | 是   | 2134   |
| `year`        | INTEGER | 否   | 否   | 1982   |
| `month`       | INTEGER | 否   | 否   | 1      |
| `nino12_anom` | REAL    | 否   | 否   | -0.24  |
| `nino12`      | REAL    | 否   | 否   | 24.28  |
| `nino3_anom`  | REAL    | 否   | 否   | 0.17   |
| `nino3`       | REAL    | 否   | 否   | 25.84  |
| `nino34_anom` | REAL    | 否   | 否   | 0.08   |
| `nino34`      | REAL    | 否   | 否   | 26.65  |
| `nino4_anom`  | REAL    | 否   | 否   | -0.21  |
| `nino4`       | REAL    | 否   | 否   | 28.01  |

#### `nino_weekly` (2,340 行)

| 列名          | 类型    | 非空 | 主键 | 样本值 |
| ------------- | ------- | ---- | ---- | ------ |
| `id`          | INTEGER | 否   | 是   | 1      |
| `year`        | INTEGER | 否   | 否   | 1981   |
| `month`       | INTEGER | 否   | 否   | 9      |
| `day`         | INTEGER | 否   | 否   | 2      |
| `nino12`      | REAL    | 否   | 否   | 20.6   |
| `nino12_anom` | REAL    | 否   | 否   | -0.1   |
| `nino3`       | REAL    | 否   | 否   | 24.8   |
| `nino3_anom`  | REAL    | 否   | 否   | -0.1   |
| `nino34`      | REAL    | 否   | 否   | 26.5   |
| `nino34_anom` | REAL    | 否   | 否   | -0.2   |
| `nino4`       | REAL    | 否   | 否   | 28.3   |
| `nino4_anom`  | REAL    | 否   | 否   | -0.3   |

#### `olr` (615 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 6691   |
| `year`  | INTEGER | 否   | 否   | 1974   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | 1.1    |

#### `omi_daily` (12,959 行)

| 列名        | 类型    | 非空 | 主键 | 样本值  |
| ----------- | ------- | ---- | ---- | ------- |
| `id`        | INTEGER | 否   | 是   | 1       |
| `year`      | REAL    | 否   | 否   | 1991.0  |
| `month`     | REAL    | 否   | 否   | 1.0     |
| `day`       | REAL    | 否   | 否   | 1.0     |
| `omi1`      | REAL    | 否   | 否   | 0.2339  |
| `omi2`      | REAL    | 否   | 否   | -0.6929 |
| `amplitude` | REAL    | 否   | 否   | 0.73132 |

#### `oni` (917 行)

| 列名     | 类型    | 非空 | 主键 | 样本值 |
| -------- | ------- | ---- | ---- | ------ |
| `id`     | INTEGER | 否   | 是   | 1      |
| `season` | TEXT    | 否   | 否   | DJF    |
| `year`   | REAL    | 否   | 否   | 1950.0 |
| `total`  | REAL    | 否   | 否   | 24.72  |
| `anom`   | REAL    | 否   | 否   | -1.53  |

#### `pac_warmpool` (930 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 931    |
| `year`  | INTEGER | 否   | 否   | 1948   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | -0.769 |

#### `pasture_drought_index` (4,472 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `id`             | INTEGER | 否   | 是   | 1                   |
| `region`         | TEXT    | 是   | 否   | argentina_pampas    |
| `year`           | INTEGER | 是   | 否   | 1980                |
| `month`          | INTEGER | 是   | 否   | 1                   |
| `precip_anomaly` | REAL    | 否   | 否   | -0.6277014652014652 |
| `temp_anomaly`   | REAL    | 否   | 否   | 0.9300617707618386  |
| `drought_score`  | REAL    | 否   | 否   | 1.0927              |

#### `pasture_ndvi` (4,320 行)

| 列名                 | 类型    | 非空 | 主键 | 样本值         |
| -------------------- | ------- | ---- | ---- | -------------- |
| `id`                 | INTEGER | 否   | 是   | 1              |
| `region`             | TEXT    | 是   | 否   | brazil_cerrado |
| `year`               | INTEGER | 是   | 否   | 1981           |
| `month`              | INTEGER | 是   | 否   | 1              |
| `soil_moisture`      | REAL    | 否   | 否   | 0.94           |
| `evapotranspiration` | REAL    | 否   | 否   | 5.54           |
| `temp`               | REAL    | 否   | 否   | 24.5           |

#### `pasture_spei` (4,472 行)

| 列名            | 类型    | 非空 | 主键 | 样本值         |
| --------------- | ------- | ---- | ---- | -------------- |
| `id`            | INTEGER | 否   | 是   | 1              |
| `region`        | TEXT    | 是   | 否   | brazil_cerrado |
| `year`          | INTEGER | 是   | 否   | 1980           |
| `month`         | INTEGER | 是   | 否   | 1              |
| `spei`          | REAL    | 否   | 否   | 0.7779         |
| `pet`           | REAL    | 否   | 否   | 0.0            |
| `water_balance` | REAL    | 否   | 否   | 184.8          |

#### `pasture_weather_125` (68,689 行)

| 列名            | 类型    | 非空 | 主键 | 样本值          |
| --------------- | ------- | ---- | ---- | --------------- |
| `id`            | INTEGER | 否   | 是   | 1               |
| `point_id`      | TEXT    | 是   | 否   | BR-01           |
| `region`        | TEXT    | 是   | 否   | brazil_cerrado  |
| `lat`           | REAL    | 否   | 否   | -15.0           |
| `lon`           | REAL    | 否   | 否   | -53.0           |
| `date`          | TEXT    | 是   | 否   | 2021-07-19      |
| `temp_mean`     | REAL    | 否   | 否   | 21.8            |
| `temp_max`      | REAL    | 否   | 否   | 27.4            |
| `temp_min`      | REAL    | 否   | 否   | 16.9            |
| `precip_sum`    | REAL    | 否   | 否   | 0.0             |
| `humidity_mean` | REAL    | 否   | 否   | 51.0            |
| `wind_speed`    | REAL    | 否   | 否   | 13.2            |
| `thi`           | REAL    | 否   | 否   | 67.61           |
| `source`        | TEXT    | 否   | 否   | open_meteo_era5 |

#### `pasture_weather_daily` (136,112 行)

| 列名            | 类型    | 非空 | 主键 | 样本值         |
| --------------- | ------- | ---- | ---- | -------------- |
| `id`            | INTEGER | 否   | 是   | 1              |
| `region`        | TEXT    | 是   | 否   | brazil_cerrado |
| `date`          | TEXT    | 是   | 否   | 1980-01-01     |
| `temp_mean`     | REAL    | 否   | 否   | 23.2           |
| `precip_sum`    | REAL    | 否   | 否   | 0.4            |
| `humidity_mean` | REAL    | 否   | 否   | 78.0           |

#### `pasture_weather_monthly` (4,472 行)

| 列名            | 类型    | 非空 | 主键 | 样本值             |
| --------------- | ------- | ---- | ---- | ------------------ |
| `id`            | INTEGER | 否   | 是   | 1                  |
| `region`        | TEXT    | 是   | 否   | brazil_cerrado     |
| `year`          | INTEGER | 是   | 否   | 1980               |
| `month`         | INTEGER | 是   | 否   | 1                  |
| `temp_mean`     | REAL    | 否   | 否   | 24.016129032258064 |
| `precip_sum`    | REAL    | 否   | 否   | 184.8              |
| `humidity_mean` | REAL    | 否   | 否   | 83.38709677419355  |
| `thi_days_gt72` | INTEGER | 否   | 否   | 31                 |

#### `pdo` (2,070 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 2809   |
| `year`  | INTEGER | 否   | 否   | 1948   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | 0.27   |

#### `qbo` (937 行)

| 列名     | 类型    | 非空 | 主键 | 样本值 |
| -------- | ------- | ---- | ---- | ------ |
| `id`     | INTEGER | 否   | 是   | 1693   |
| `year`   | INTEGER | 否   | 否   | 1979   |
| `month`  | INTEGER | 否   | 否   | 1      |
| `qbo_30` | REAL    | 否   | 否   | 1.86   |
| `qbo_50` | REAL    | 否   | 否   | 0.99   |

#### `roni` (917 行)

| 列名     | 类型    | 非空 | 主键 | 样本值 |
| -------- | ------- | ---- | ---- | ------ |
| `id`     | INTEGER | 否   | 是   | 1      |
| `season` | TEXT    | 否   | 否   | DJF    |
| `year`   | REAL    | 否   | 否   | 1950.0 |
| `anom`   | REAL    | 否   | 否   | -1.47  |

#### `soi` (906 行)

| 列名     | 类型    | 非空 | 主键 | 样本值 |
| -------- | ------- | ---- | ---- | ------ |
| `id`     | INTEGER | 否   | 是   | 6337   |
| `year`   | INTEGER | 否   | 否   | 1951   |
| `month`  | INTEGER | 否   | 否   | 1      |
| `soi`    | REAL    | 否   | 否   | 1.5    |
| `soi_3m` | REAL    | 否   | 否   | 0.8    |

#### `teleconn` (918 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 2755   |
| `year`  | INTEGER | 否   | 否   | 1950   |
| `month` | INTEGER | 否   | 否   | 1      |
| `pna`   | REAL    | 否   | 否   | -2.34  |
| `wp`    | REAL    | 否   | 否   | -1.69  |
| `epnp`  | REAL    | 否   | 否   | 0.91   |

#### `tna_tsa` (941 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 2821   |
| `year`  | INTEGER | 否   | 否   | 1948   |
| `month` | INTEGER | 否   | 否   | 1      |
| `tna`   | REAL    | 否   | 否   | -0.08  |
| `tsa`   | REAL    | 否   | 否   | -0.55  |

#### `tni` (939 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 2803   |
| `year`  | INTEGER | 否   | 否   | 1948   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | 0.454  |

#### `us_pdsi_state` (23,670 行)

| 列名         | 类型    | 非空 | 主键 | 样本值 |
| ------------ | ------- | ---- | ---- | ------ |
| `id`         | INTEGER | 否   | 是   | 1      |
| `state_code` | TEXT    | 是   | 否   | TX     |
| `state_name` | TEXT    | 否   | 否   | Texas  |
| `year`       | INTEGER | 是   | 否   | 1895   |
| `month`      | INTEGER | 是   | 否   | 1      |
| `pdsi`       | REAL    | 否   | 否   | 0.32   |

#### `wasde_data` (30,888 行)

| 列名        | 类型    | 非空 | 主键 | 样本值              |
| ----------- | ------- | ---- | ---- | ------------------- |
| `id`        | INTEGER | 否   | 是   | 1                   |
| `date`      | TEXT    | 是   | 否   | 2014-01-10          |
| `commodity` | TEXT    | 是   | 否   | Corn                |
| `region`    | TEXT    | 是   | 否   | World               |
| `metric`    | TEXT    | 是   | 否   | Production          |
| `value`     | REAL    | 否   | 否   | 1034.7              |
| `unit`      | TEXT    | 否   | 否   | Million Metric Tons |

#### `wb_pink_sheet` (4,596 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `id`             | INTEGER | 否   | 是   | 1                   |
| `date`           | TEXT    | 是   | 否   | 1960-01-01          |
| `commodity_code` | TEXT    | 是   | 否   | soybeans            |
| `commodity_name` | TEXT    | 是   | 否   | Soybeans (US)       |
| `value`          | REAL    | 否   | 否   | 94.0                |
| `unit`           | TEXT    | 是   | 否   | $/mt                |
| `inserted_at`    | TEXT    | 是   | 否   | 2026-07-24 05:20:53 |

#### `whwp` (941 行)

| 列名    | 类型    | 非空 | 主键 | 样本值 |
| ------- | ------- | ---- | ---- | ------ |
| `id`    | INTEGER | 否   | 是   | 1897   |
| `year`  | INTEGER | 否   | 否   | 1948   |
| `month` | INTEGER | 否   | 否   | 1      |
| `value` | REAL    | 否   | 否   | -0.38  |

</details>

### 📦 cattle_comtrade.db

- **数据源**: `comtrade`
- **表数**: 3

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `comtrade_trade` | 4,845 | 9 | reporter_code, reporter_name, year, hs_code, hs_name, flow, qty_kg, value_usd, row_hash |
| `comtrade_trade_by_partner` | 8,626 | 14 | reporter_code, reporter_name, year, hs_code, hs_name, flow, partner_code, partner_iso, partner_desc, partner_name_en, partner_name_cn, qty_kg, value_usd, row_hash |
| `fetch_state` | 5,754 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `comtrade_trade` (4,845 行)

| 列名            | 类型    | 非空 | 主键 | 样本值                           |
| --------------- | ------- | ---- | ---- | -------------------------------- |
| `reporter_code` | INTEGER | 否   | 是   | 76                               |
| `reporter_name` | TEXT    | 否   | 否   | 巴西                             |
| `year`          | INTEGER | 否   | 是   | 2000                             |
| `hs_code`       | TEXT    | 否   | 是   | 0102                             |
| `hs_name`       | TEXT    | 否   | 否   | 活牛                             |
| `flow`          | TEXT    | 否   | 是   | X                                |
| `qty_kg`        | REAL    | 否   | 否   | 82350.0                          |
| `value_usd`     | REAL    | 否   | 否   | 213645.0                         |
| `row_hash`      | TEXT    | 否   | 否   | 9eb4074cf8f9f4d1b64a09d49c79e5c1 |

#### `comtrade_trade_by_partner` (8,626 行)

| 列名              | 类型    | 非空 | 主键 | 样本值              |
| ----------------- | ------- | ---- | ---- | ------------------- |
| `reporter_code`   | INTEGER | 否   | 是   | 156                 |
| `reporter_name`   | TEXT    | 否   | 否   | 中国                |
| `year`            | INTEGER | 否   | 是   | 2024                |
| `hs_code`         | TEXT    | 否   | 是   | 0201                |
| `hs_name`         | TEXT    | 否   | 否   | 鲜冷牛肉            |
| `flow`            | TEXT    | 否   | 是   | M                   |
| `partner_code`    | INTEGER | 否   | 是   | 112                 |
| `partner_iso`     | TEXT    | 否   | 否   | NULL                |
| `partner_desc`    | TEXT    | 否   | 否   | NULL                |
| `partner_name_en` | TEXT    | 否   | 否   | Belarus             |
| `partner_name_cn` | TEXT    | 否   | 否   | 白俄罗斯            |
| `qty_kg`          | REAL    | 否   | 否   | 604903.0            |
| `value_usd`       | REAL    | 否   | 否   | 3172184.0           |
| `row_hash`        | TEXT    | 否   | 否   | 156_112_0201_M_2024 |

#### `fetch_state` (5,754 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | un_comtrade         |
| `dataset`        | TEXT    | 否   | 是   | 76_0102_X_2000      |
| `slice_key`      | TEXT    | 否   | 是   | v1                  |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 3                   |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-03 14:34:07 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

</details>

### 📦 cattle_europe.db

- **数据源**: `europe`, `agridata`
- **表数**: 19

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 2 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `agridata_beef_prices` | 132,752 | 12 | id, member_state_code, member_state_name, product_category, product_name, begin_date, end_date, price, price_currency, price_unit, week_number, created_at |
| `agridata_cereal_prices` | 182,858 | 13 | id, member_state_code, member_state_name, product_name, begin_date, end_date, price, price_currency, price_unit, market_name, stage_name, week_number, created_at |
| `agridata_dairy_prices` | 69,209 | 10 | id, member_state_code, member_state_name, product_name, begin_date, end_date, price, price_currency, price_unit, created_at |
| `agridata_pigmeat_prices` | 24,532 | 11 | id, member_state_code, member_state_name, product_category, product_name, begin_date, end_date, price, price_currency, price_unit, created_at |
| `agridata_raw_milk_prices` | 7,039 | 10 | id, member_state_code, member_state_name, product_name, begin_date, end_date, price, price_currency, price_unit, created_at |
| `agridata_sheep_prices` | 18,319 | 11 | id, member_state_code, member_state_name, product_category, product_name, begin_date, end_date, price, price_currency, price_unit, created_at |
| `comext_beef_trade` | 1,992 | 7 | product, flow, time, value, unit, reporter, partner |
| `euro_cattle_herds_v2` | 38,655 | 5 | year, animals, geo, value, unit |
| `euro_crop_price` | 36,653 | 8 | crop_item_es, unit, geo_es, year, month, period, value, row_hash |
| `euro_fatprot` | 2,144 | 7 | prodmilk_es, prodmilk_zh, milkitem_es, geo_es, year, value, row_hash |
| `euro_meat_balance` | 4,275 | 8 | meat_item_es, balance_item_es, unit, geo_es, year, period, value, row_hash |
| `euro_meat_prod` | 515,337 | 9 | meat_es, meat_zh, unit, geo_es, geo_zh, period, year, value, row_hash |
| `euro_milk` | 18,840 | 9 | milkitem_es, dairyprod_es, dairyprod_zh, unit, geo_es, geo_zh, year, value, row_hash |
| `euro_milk_price` | 11,590 | 9 | milkitem_es, dairyprod_es, unit, geo_es, year, month, period, value, row_hash |
| `euro_pig_herds` | 34,339 | 6 | freq, unit, animals, month, geo, value |
| `euro_price_idx` | 27,150 | 9 | price_item_es, price_adj, unit, geo_es, year, month, period, value, row_hash |
| `euro_slaughter` | 88,999 | 8 | animals_es, animals_zh, geo_es, geo_zh, month_period, year, value, row_hash |
| `fetch_state` | 16 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (2 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2026-06-22          |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-07-31 18:37:06 |
| `last_date`     | TEXT    | 否   | 否   | 69209               |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | agridata            |
| `updated_at`    | TEXT    | 是   | 否   | 2026-07-31 18:37:06 |

#### `agridata_beef_prices` (132,752 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 564462              |
| `member_state_code` | TEXT    | 是   | 否   | AT                  |
| `member_state_name` | TEXT    | 否   | 否   | Austria             |
| `product_category`  | TEXT    | 是   | 否   | Cows                |
| `product_name`      | TEXT    | 是   | 否   |                     |
| `begin_date`        | TEXT    | 是   | 否   | 2026-06-22          |
| `end_date`          | TEXT    | 否   | 否   | 2026-06-28          |
| `price`             | REAL    | 是   | 否   | 606.33              |
| `price_currency`    | TEXT    | 否   | 否   | EUR                 |
| `price_unit`        | TEXT    | 否   | 否   | €/100Kg             |
| `week_number`       | INTEGER | 否   | 否   | NULL                |
| `created_at`        | TEXT    | 否   | 否   | 2026-07-31 12:02:32 |

#### `agridata_cereal_prices` (182,858 行)

| 列名                | 类型    | 非空 | 主键 | 样本值                        |
| ------------------- | ------- | ---- | ---- | ----------------------------- |
| `id`                | INTEGER | 否   | 是   | 183953                        |
| `member_state_code` | TEXT    | 是   | 否   | BE                            |
| `member_state_name` | TEXT    | 否   | 否   | Belgium                       |
| `product_name`      | TEXT    | 是   | 否   | Feed maize                    |
| `begin_date`        | TEXT    | 是   | 否   | 2026-06-22                    |
| `end_date`          | TEXT    | 否   | 否   | 2026-06-28                    |
| `price`             | REAL    | 是   | 否   | 213.0                         |
| `price_currency`    | TEXT    | 否   | 否   | EUR                           |
| `price_unit`        | TEXT    | 否   | 否   | €/tonne                       |
| `market_name`       | TEXT    | 否   | 否   | Brussel - Bruxelles           |
| `stage_name`        | TEXT    | 否   | 否   | Brussel - Bruxelles - DEPPROD |
| `week_number`       | INTEGER | 否   | 否   | 52                            |
| `created_at`        | TEXT    | 否   | 否   | 2026-07-31 12:03:02           |

#### `agridata_dairy_prices` (69,209 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `member_state_code` | TEXT    | 是   | 否   | AT                  |
| `member_state_name` | TEXT    | 否   | 否   | Austria             |
| `product_name`      | TEXT    | 是   | 否   | EMMENTAL            |
| `begin_date`        | TEXT    | 是   | 否   | 2026-06-22          |
| `end_date`          | TEXT    | 否   | 否   | 2026-06-28          |
| `price`             | REAL    | 是   | 否   | 607.85              |
| `price_currency`    | TEXT    | 否   | 否   | EUR                 |
| `price_unit`        | TEXT    | 否   | 否   | €/100Kg             |
| `created_at`        | TEXT    | 否   | 否   | 2026-07-31 12:03:09 |

#### `agridata_pigmeat_prices` (24,532 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `member_state_code` | TEXT    | 是   | 否   | AT                  |
| `member_state_name` | TEXT    | 否   | 否   | Austria             |
| `product_category`  | TEXT    | 是   | 否   |                     |
| `product_name`      | TEXT    | 是   | 否   |                     |
| `begin_date`        | TEXT    | 是   | 否   | 2026-06-22          |
| `end_date`          | TEXT    | 否   | 否   | 2026-06-28          |
| `price`             | REAL    | 是   | 否   | 184.08              |
| `price_currency`    | TEXT    | 否   | 否   | EUR                 |
| `price_unit`        | TEXT    | 否   | 否   | €/100Kg             |
| `created_at`        | TEXT    | 否   | 否   | 2026-07-31 17:20:17 |

#### `agridata_raw_milk_prices` (7,039 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `member_state_code` | TEXT    | 是   | 否   | AT                  |
| `member_state_name` | TEXT    | 否   | 否   | Austria             |
| `product_name`      | TEXT    | 是   | 否   | Raw milk            |
| `begin_date`        | TEXT    | 是   | 否   | 2026-06-01          |
| `end_date`          | TEXT    | 否   | 否   | 2026-06-30          |
| `price`             | REAL    | 是   | 否   | 45.18               |
| `price_currency`    | TEXT    | 否   | 否   | EUR                 |
| `price_unit`        | TEXT    | 否   | 否   | €/100Kg             |
| `created_at`        | TEXT    | 否   | 否   | 2026-07-31 12:03:10 |

#### `agridata_sheep_prices` (18,319 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `member_state_code` | TEXT    | 是   | 否   | AT                  |
| `member_state_name` | TEXT    | 否   | 否   | Austria             |
| `product_category`  | TEXT    | 是   | 否   | Heavy Lamb          |
| `product_name`      | TEXT    | 是   | 否   |                     |
| `begin_date`        | TEXT    | 是   | 否   | 2026-06-22          |
| `end_date`          | TEXT    | 否   | 否   | 2026-06-28          |
| `price`             | REAL    | 是   | 否   | 753.0               |
| `price_currency`    | TEXT    | 否   | 否   | EUR                 |
| `price_unit`        | TEXT    | 否   | 否   | €/100Kg             |
| `created_at`        | TEXT    | 否   | 否   | 2026-07-31 17:20:21 |

#### `comext_beef_trade` (1,992 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                                    |
| ---------- | ---- | ---- | ---- | ----------------------------------------- |
| `product`  | TEXT | 否   | 否   | Food, drinks and tobacco                  |
| `flow`     | TEXT | 否   | 否   | 2                                         |
| `time`     | TEXT | 否   | 否   | 2014                                      |
| `value`    | TEXT | 否   | 否   | 7226.9                                    |
| `unit`     | TEXT | 否   | 否   | VALUE_IN_EUROS                            |
| `reporter` | TEXT | 否   | 否   | Austria                                   |
| `partner`  | REAL | 否   | 否   | European Union - 27 countries (from 2020) |

#### `euro_cattle_herds_v2` (38,655 行)

| 列名      | 类型    | 非空 | 主键 | 样本值              |
| --------- | ------- | ---- | ---- | ------------------- |
| `year`    | INTEGER | 否   | 否   | 1993                |
| `animals` | TEXT    | 否   | 否   | Live bovine animals |
| `geo`     | TEXT    | 否   | 否   | Austria             |
| `value`   | REAL    | 否   | 否   | 2350.54             |
| `unit`    | TEXT    | 否   | 否   | Thousand heads      |

#### `euro_crop_price` (36,653 行)

| 列名           | 类型    | 非空 | 主键 | 样本值                           |
| -------------- | ------- | ---- | ---- | -------------------------------- |
| `crop_item_es` | TEXT    | 否   | 否   | ?                                |
| `unit`         | TEXT    | 否   | 否   | ?                                |
| `geo_es`       | TEXT    | 否   | 否   | AT                               |
| `year`         | INTEGER | 否   | 否   | 2000                             |
| `month`        | INTEGER | 否   | 否   | 0                                |
| `period`       | TEXT    | 否   | 否   | 2000                             |
| `value`        | REAL    | 否   | 否   | 11.05                            |
| `row_hash`     | TEXT    | 否   | 否   | cf97f36c6c61874b6d3f723b2b66673b |

#### `euro_fatprot` (2,144 行)

| 列名          | 类型    | 非空 | 主键 | 样本值                           |
| ------------- | ------- | ---- | ---- | -------------------------------- |
| `prodmilk_es` | TEXT    | 否   | 否   | MC001                            |
| `prodmilk_zh` | TEXT    | 否   | 否   | MC001                            |
| `milkitem_es` | TEXT    | 否   | 否   | FCA                              |
| `geo_es`      | TEXT    | 否   | 否   | AL                               |
| `year`        | INTEGER | 否   | 否   | 2014                             |
| `value`       | REAL    | 否   | 否   | 3.73                             |
| `row_hash`    | TEXT    | 否   | 否   | 5798d00cc8bac6bee8d01277ef939469 |

#### `euro_meat_balance` (4,275 行)

| 列名              | 类型    | 非空 | 主键 | 样本值                           |
| ----------------- | ------- | ---- | ---- | -------------------------------- |
| `meat_item_es`    | TEXT    | 否   | 否   | B1000                            |
| `balance_item_es` | TEXT    | 否   | 否   | SLAUGHT                          |
| `unit`            | TEXT    | 否   | 否   | KG_HD                            |
| `geo_es`          | TEXT    | 否   | 否   | AL                               |
| `year`            | INTEGER | 否   | 否   | 2025                             |
| `period`          | TEXT    | 否   | 否   | 2025                             |
| `value`           | REAL    | 否   | 否   | 115.43                           |
| `row_hash`        | TEXT    | 否   | 否   | 0db2fb49bb605956703e0d903beea2e4 |

#### `euro_meat_prod` (515,337 行)

| 列名       | 类型    | 非空 | 主键 | 样本值                           |
| ---------- | ------- | ---- | ---- | -------------------------------- |
| `meat_es`  | TEXT    | 否   | 否   | B1000                            |
| `meat_zh`  | TEXT    | 否   | 否   | 牛肉总计                         |
| `unit`     | TEXT    | 否   | 否   | KG_HD                            |
| `geo_es`   | TEXT    | 否   | 否   | AL                               |
| `geo_zh`   | TEXT    | 否   | 否   | 阿拉戈斯                         |
| `period`   | TEXT    | 否   | 否   | 2025-01                          |
| `year`     | INTEGER | 否   | 否   | 2025                             |
| `value`    | REAL    | 否   | 否   | 113.37                           |
| `row_hash` | TEXT    | 否   | 是   | f6f24c0102692b51597d2c6a13cb9431 |

#### `euro_milk` (18,840 行)

| 列名           | 类型    | 非空 | 主键 | 样本值                           |
| -------------- | ------- | ---- | ---- | -------------------------------- |
| `milkitem_es`  | TEXT    | 否   | 否   | FAT                              |
| `dairyprod_es` | TEXT    | 否   | 否   | D1110D                           |
| `dairyprod_zh` | TEXT    | 否   | 否   | 生牛乳(交奶)                     |
| `unit`         | TEXT    | 否   | 否   | PC                               |
| `geo_es`       | TEXT    | 否   | 否   | AT                               |
| `geo_zh`       | TEXT    | 否   | 否   | 奥地利                           |
| `year`         | INTEGER | 否   | 否   | 2025                             |
| `value`        | REAL    | 否   | 否   | 50.55                            |
| `row_hash`     | TEXT    | 否   | 是   | 48669f4a62fd56769de5f1a851e6f924 |

#### `euro_milk_price` (11,590 行)

| 列名           | 类型    | 非空 | 主键 | 样本值                           |
| -------------- | ------- | ---- | ---- | -------------------------------- |
| `milkitem_es`  | TEXT    | 否   | 否   | PRO                              |
| `dairyprod_es` | TEXT    | 否   | 否   | D1110A                           |
| `unit`         | TEXT    | 否   | 否   | ?                                |
| `geo_es`       | TEXT    | 否   | 否   | AL                               |
| `year`         | INTEGER | 否   | 否   | 2021                             |
| `month`        | INTEGER | 否   | 否   | 0                                |
| `period`       | TEXT    | 否   | 否   | 2021                             |
| `value`        | REAL    | 否   | 否   | 859.38                           |
| `row_hash`     | TEXT    | 否   | 否   | d6e526502656b6d01688e74a3085034e |

#### `euro_pig_herds` (34,339 行)

| 列名      | 类型 | 非空 | 主键 | 样本值 |
| --------- | ---- | ---- | ---- | ------ |
| `freq`    | TEXT | 否   | 否   | 1450   |
| `unit`    | TEXT | 否   | 否   | NULL   |
| `animals` | TEXT | 否   | 否   | NULL   |
| `month`   | TEXT | 否   | 否   | NULL   |
| `geo`     | TEXT | 否   | 否   | NULL   |
| `value`   | REAL | 否   | 否   | 3680.8 |

#### `euro_price_idx` (27,150 行)

| 列名            | 类型    | 非空 | 主键 | 样本值                           |
| --------------- | ------- | ---- | ---- | -------------------------------- |
| `price_item_es` | TEXT    | 否   | 否   | AM010000                         |
| `price_adj`     | TEXT    | 否   | 否   | NI                               |
| `unit`          | TEXT    | 否   | 否   | I15                              |
| `geo_es`        | TEXT    | 否   | 否   | AT                               |
| `year`          | INTEGER | 否   | 否   | 2023                             |
| `month`         | INTEGER | 否   | 否   | 0                                |
| `period`        | TEXT    | 否   | 否   | 2023                             |
| `value`         | REAL    | 否   | 否   | 137.2                            |
| `row_hash`      | TEXT    | 否   | 否   | 613d6ba1a3f40256d4ba6f9c547d461a |

#### `euro_slaughter` (88,999 行)

| 列名           | 类型    | 非空 | 主键 | 样本值                           |
| -------------- | ------- | ---- | ---- | -------------------------------- |
| `animals_es`   | TEXT    | 否   | 否   | A2000                            |
| `animals_zh`   | TEXT    | 否   | 否   | 活牛总计                         |
| `geo_es`       | TEXT    | 否   | 否   | AT                               |
| `geo_zh`       | TEXT    | 否   | 否   | 奥地利                           |
| `month_period` | TEXT    | 否   | 否   | May-June                         |
| `year`         | INTEGER | 否   | 否   | 1993                             |
| `value`        | REAL    | 否   | 否   | 2350.54                          |
| `row_hash`     | TEXT    | 否   | 是   | 798da6eb8c5ce859da670561e6271ea7 |

#### `fetch_state` (16 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | eurostat_agri       |
| `dataset`        | TEXT    | 否   | 是   | apro_mt_pwgtm       |
| `slice_key`      | TEXT    | 否   | 是   | apro_mt_pwgtm       |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 257217              |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-06 16:44:39 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

</details>

### 📦 cattle_fao.db

- **数据源**: `fao`
- **表数**: 6

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `fao_prices` | 75,509 | 6 | area, item, element, unit, year, value |
| `fao_production_crops_livestock_e_areacodes` | 244 | 4 | id, area_code, m49_code, area |
| `fao_production_crops_livestock_e_elements` | 20 | 3 | id, element_code, element |
| `fao_production_crops_livestock_e_flags` | 5 | 3 | id, flag, description |
| `fao_production_crops_livestock_e_itemcodes` | 312 | 4 | id, item_code, cpc_code, item |
| `fetch_state` | 5 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `fao_prices` (75,509 行)

| 列名      | 类型 | 非空 | 主键 | 样本值                                 |
| --------- | ---- | ---- | ---- | -------------------------------------- |
| `area`    | TEXT | 否   | 否   | Argentina                              |
| `item`    | TEXT | 否   | 否   | Almonds, in shell                      |
| `element` | TEXT | 否   | 否   | Producer Price Index (2014-2016 = 100) |
| `unit`    | TEXT | 否   | 否   |                                        |
| `year`    | TEXT | 否   | 否   | 1991                                   |
| `value`   | TEXT | 否   | 否   | 6.490000                               |

#### `fao_production_crops_livestock_e_areacodes` (244 行)

| 列名        | 类型    | 非空 | 主键 | 样本值      |
| ----------- | ------- | ---- | ---- | ----------- |
| `id`        | INTEGER | 否   | 是   | 1           |
| `area_code` | TEXT    | 否   | 否   | 2           |
| `m49_code`  | TEXT    | 否   | 否   | '004        |
| `area`      | TEXT    | 否   | 否   | Afghanistan |

#### `fao_production_crops_livestock_e_elements` (20 行)

| 列名           | 类型    | 非空 | 主键 | 样本值         |
| -------------- | ------- | ---- | ---- | -------------- |
| `id`           | INTEGER | 否   | 是   | 1              |
| `element_code` | TEXT    | 否   | 否   | 5312           |
| `element`      | TEXT    | 否   | 否   | Area harvested |

#### `fao_production_crops_livestock_e_flags` (5 行)

| 列名          | 类型    | 非空 | 主键 | 样本值          |
| ------------- | ------- | ---- | ---- | --------------- |
| `id`          | INTEGER | 否   | 是   | 1               |
| `flag`        | TEXT    | 否   | 否   | A               |
| `description` | TEXT    | 否   | 否   | Official figure |

#### `fao_production_crops_livestock_e_itemcodes` (312 行)

| 列名        | 类型    | 非空 | 主键 | 样本值                  |
| ----------- | ------- | ---- | ---- | ----------------------- |
| `id`        | INTEGER | 否   | 是   | 1                       |
| `item_code` | TEXT    | 否   | 否   | 809                     |
| `cpc_code`  | TEXT    | 否   | 否   | '01929.07               |
| `item`      | TEXT    | 否   | 否   | Abaca; manila hemp; raw |

#### `fetch_state` (5 行)

| 列名             | 类型    | 非空 | 主键 | 样本值                                     |
| ---------------- | ------- | ---- | ---- | ------------------------------------------ |
| `source`         | TEXT    | 否   | 是   | fao                                        |
| `dataset`        | TEXT    | 否   | 是   | fao_production_crops_livestock_e_areacodes |
| `slice_key`      | TEXT    | 否   | 是   | meta_areacodes                             |
| `completed`      | INTEGER | 否   | 否   | 1                                          |
| `row_count`      | INTEGER | 否   | 否   | 244                                        |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-07 02:53:59                        |
| `last_data_date` | TEXT    | 否   | 否   |                                            |

</details>

### 📦 cattle_global.db

- **数据源**: `oecd`, `imf_weo`
- **表数**: 3

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 1 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `imf_weo` | 480 | 8 | id, year, country_code, country_name, indicator_code, indicator_name, value, inserted_at |
| `oecd_meat_consumption` | 240 | 8 | id, country_code, country_name, year, value, is_forecast, created_at, updated_at |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (1 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2025                |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-07-31 18:37:16 |
| `last_date`     | TEXT    | 否   | 否   | 480                 |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | imf_weo             |
| `updated_at`    | TEXT    | 是   | 否   | 2026-07-31 18:37:16 |

#### `imf_weo` (480 行)

| 列名             | 类型    | 非空 | 主键 | 样本值                      |
| ---------------- | ------- | ---- | ---- | --------------------------- |
| `id`             | INTEGER | 否   | 是   | 1                           |
| `year`           | INTEGER | 是   | 否   | 2018                        |
| `country_code`   | TEXT    | 是   | 否   | USA                         |
| `country_name`   | TEXT    | 是   | 否   | United States               |
| `indicator_code` | TEXT    | 是   | 否   | NGDPD                       |
| `indicator_name` | TEXT    | 是   | 否   | GDP (current USD, billions) |
| `value`          | REAL    | 否   | 否   | 25557.71                    |
| `inserted_at`    | TEXT    | 是   | 否   | 2026-07-22 16:09:48         |

#### `oecd_meat_consumption` (240 行)

| 列名           | 类型    | 非空 | 主键 | 样本值                           |
| -------------- | ------- | ---- | ---- | -------------------------------- |
| `id`           | INTEGER | 否   | 是   | 721                              |
| `country_code` | TEXT    | 是   | 否   | USA                              |
| `country_name` | TEXT    | 是   | 否   | 美国                             |
| `year`         | INTEGER | 是   | 否   | 2010                             |
| `value`        | REAL    | 是   | 否   | 25.5                             |
| `is_forecast`  | INTEGER | 是   | 否   | 0                                |
| `created_at`   | TEXT    | 是   | 否   | 2026-07-31T18:27:43.575601+00:00 |
| `updated_at`   | TEXT    | 是   | 否   | 2026-07-31T18:27:43.575601+00:00 |

</details>

### 📦 cattle_japan.db

- **数据源**: `japan`, `japan_estat`
- **表数**: 8

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 1 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `japan_estat_inventory` | 964 | 6 | id, date, area, category, head_count, inserted_at |
| `japan_estat_price` | 13 | 7 | id, date, area, category, price_jpy_per_kg, price_jpy_per_head, inserted_at |
| `japan_estat_production` | 22,741 | 7 | id, date, area, category, production_kg, head_count, inserted_at |
| `japan_estat_slaughter` | 22,741 | 7 | id, date, area, category, head_count, carcass_weight_kg, inserted_at |
| `japan_estat_trade` | 25 | 8 | id, date, flow, partner, product, quantity_kg, value_jpy, inserted_at |
| `japan_imports` | 106 | 7 | id, date, origin, product, value_jpy, quantity_kg, inserted_at |
| `japan_production` | 96 | 7 | id, date, category, head_count, carcass_weight_kg, price_jpy_per_kg, inserted_at |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (1 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2025-12-01          |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-08-01 05:55:59 |
| `last_date`     | TEXT    | 否   | 否   | japan_maff          |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | 0                   |
| `updated_at`    | TEXT    | 是   | 否   | 2026-08-01 05:55:59 |

#### `japan_estat_inventory` (964 行)

| 列名          | 类型    | 非空 | 主键 | 样本值              |
| ------------- | ------- | ---- | ---- | ------------------- |
| `id`          | INTEGER | 否   | 是   | 2016                |
| `date`        | TEXT    | 是   | 否   | 1960-01-01          |
| `area`        | TEXT    | 是   | 否   | 全国                |
| `category`    | TEXT    | 是   | 否   | 飼養頭数\_合計      |
| `head_count`  | INTEGER | 否   | 否   | 2340000             |
| `inserted_at` | TEXT    | 是   | 否   | 2026-07-31 05:38:15 |

#### `japan_estat_price` (13 行)

| 列名                 | 类型    | 非空 | 主键 | 样本值              |
| -------------------- | ------- | ---- | ---- | ------------------- |
| `id`                 | INTEGER | 否   | 是   | 5825                |
| `date`               | TEXT    | 是   | 否   | 2020-01-01          |
| `area`               | TEXT    | 是   | 否   | 全国                |
| `category`           | TEXT    | 是   | 否   | 全国合計\_年計      |
| `price_jpy_per_kg`   | REAL    | 否   | 否   | 1825.0              |
| `price_jpy_per_head` | REAL    | 否   | 否   | NULL                |
| `inserted_at`        | TEXT    | 是   | 否   | 2026-07-31 05:38:15 |

#### `japan_estat_production` (22,741 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `id`            | INTEGER | 否   | 是   | 960337              |
| `date`          | TEXT    | 是   | 否   | 2017-01-01          |
| `area`          | TEXT    | 是   | 否   | 全国                |
| `category`      | TEXT    | 是   | 否   | 牛合計              |
| `production_kg` | REAL    | 否   | 否   | 418076400.0         |
| `head_count`    | INTEGER | 否   | 否   | 1045191             |
| `inserted_at`   | TEXT    | 是   | 否   | 2026-07-31 05:38:14 |

#### `japan_estat_slaughter` (22,741 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1920673             |
| `date`              | TEXT    | 是   | 否   | 2017-01-01          |
| `area`              | TEXT    | 是   | 否   | 全国                |
| `category`          | TEXT    | 是   | 否   | 牛合計              |
| `head_count`        | INTEGER | 否   | 否   | 1045191             |
| `carcass_weight_kg` | REAL    | 否   | 否   | NULL                |
| `inserted_at`       | TEXT    | 是   | 否   | 2026-07-31 05:38:09 |

#### `japan_estat_trade` (25 行)

| 列名          | 类型    | 非空 | 主键 | 样本值              |
| ------------- | ------- | ---- | ---- | ------------------- |
| `id`          | INTEGER | 否   | 是   | 1                   |
| `date`        | TEXT    | 是   | 否   | 2024-01-01          |
| `flow`        | TEXT    | 是   | 否   | import              |
| `partner`     | TEXT    | 是   | 否   | AUS                 |
| `product`     | TEXT    | 是   | 否   | Beef Fresh/Chilled  |
| `quantity_kg` | REAL    | 否   | 否   | 97062245.0          |
| `value_jpy`   | REAL    | 否   | 否   | 771583720.046       |
| `inserted_at` | TEXT    | 是   | 否   | 2026-07-31 04:35:51 |

#### `japan_imports` (106 行)

| 列名          | 类型    | 非空 | 主键 | 样本值              |
| ------------- | ------- | ---- | ---- | ------------------- |
| `id`          | INTEGER | 否   | 是   | 1                   |
| `date`        | TEXT    | 是   | 否   | 2018-01-01          |
| `origin`      | TEXT    | 是   | 否   | Australia           |
| `product`     | TEXT    | 是   | 否   | Beef                |
| `value_jpy`   | REAL    | 否   | 否   | 179275860.0         |
| `quantity_kg` | REAL    | 否   | 否   | 42382000.0          |
| `inserted_at` | TEXT    | 是   | 否   | 2026-07-22 16:11:21 |

#### `japan_production` (96 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `date`              | TEXT    | 是   | 否   | 2018-01-01          |
| `category`          | TEXT    | 是   | 否   | Wagyu               |
| `head_count`        | INTEGER | 否   | 否   | 77605               |
| `carcass_weight_kg` | REAL    | 否   | 否   | 313.1               |
| `price_jpy_per_kg`  | REAL    | 否   | 否   | 27.0                |
| `inserted_at`       | TEXT    | 是   | 否   | 2026-07-22 16:11:21 |

</details>

### 📦 cattle_korea.db

- **数据源**: `korea`
- **表数**: 3

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 1 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `korea_hanwoo` | 96 | 8 | id, date, category, grade, head_count, price_krw_per_kg, carcass_weight_kg, inserted_at |
| `korea_imports` | 105 | 7 | id, date, origin, product, value_usd, quantity_kg, inserted_at |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (1 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2025-12-01          |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-08-01 07:16:57 |
| `last_date`     | TEXT    | 否   | 否   | korea_krei          |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | 0                   |
| `updated_at`    | TEXT    | 是   | 否   | 2026-08-01 07:16:57 |

#### `korea_hanwoo` (96 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `date`              | TEXT    | 是   | 否   | 2018-01-01          |
| `category`          | TEXT    | 是   | 否   | Hanwoo              |
| `grade`             | TEXT    | 是   | 否   | 1++                 |
| `head_count`        | INTEGER | 否   | 否   | 74926               |
| `price_krw_per_kg`  | REAL    | 否   | 否   | 319.8               |
| `carcass_weight_kg` | REAL    | 否   | 否   | 47.0                |
| `inserted_at`       | TEXT    | 是   | 否   | 2026-07-22 16:11:21 |

#### `korea_imports` (105 行)

| 列名          | 类型    | 非空 | 主键 | 样本值              |
| ------------- | ------- | ---- | ---- | ------------------- |
| `id`          | INTEGER | 否   | 是   | 1                   |
| `date`        | TEXT    | 是   | 否   | 2018-01-01          |
| `origin`      | TEXT    | 是   | 否   | USA                 |
| `product`     | TEXT    | 是   | 否   | Beef                |
| `value_usd`   | REAL    | 否   | 否   | 220470000.0         |
| `quantity_kg` | REAL    | 否   | 否   | 36745000.0          |
| `inserted_at` | TEXT    | 是   | 否   | 2026-07-22 16:11:21 |

</details>

### 📦 cattle_mexico.db

- **数据源**: `mexico`
- **表数**: 3

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 1 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `mexico_exports` | 103 | 7 | id, date, destination, product, value_usd, quantity_kg, inserted_at |
| `mexico_slaughter` | 96 | 9 | id, date, state, species, category, head_count, carcass_weight_kg, unit, inserted_at |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (1 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2025-12-01          |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-08-01 07:16:57 |
| `last_date`     | TEXT    | 否   | 否   | mexico_senasica     |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | 0                   |
| `updated_at`    | TEXT    | 是   | 否   | 2026-08-01 07:16:57 |

#### `mexico_exports` (103 行)

| 列名          | 类型    | 非空 | 主键 | 样本值              |
| ------------- | ------- | ---- | ---- | ------------------- |
| `id`          | INTEGER | 否   | 是   | 1                   |
| `date`        | TEXT    | 是   | 否   | 2018-01-01          |
| `destination` | TEXT    | 是   | 否   | USA                 |
| `product`     | TEXT    | 是   | 否   | Beef                |
| `value_usd`   | REAL    | 否   | 否   | 127036910.0         |
| `quantity_kg` | REAL    | 否   | 否   | 19943000.0          |
| `inserted_at` | TEXT    | 是   | 否   | 2026-07-22 16:11:21 |

#### `mexico_slaughter` (96 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `date`              | TEXT    | 是   | 否   | 2024-01-01          |
| `state`             | TEXT    | 是   | 否   | National            |
| `species`           | TEXT    | 是   | 否   | Cattle              |
| `category`          | TEXT    | 是   | 否   | All                 |
| `head_count`        | INTEGER | 否   | 否   | 500000              |
| `carcass_weight_kg` | REAL    | 否   | 否   | 280.0               |
| `unit`              | TEXT    | 是   | 否   | head                |
| `inserted_at`       | TEXT    | 是   | 否   | 2026-07-22 16:11:47 |

</details>

### 📦 cattle_mla.db

- **数据源**: `mla`
- **表数**: 17

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `fetch_state_v1_backup` | 5,300 | 5 | report_name, year, chunk, completed, last_data_date |
| `fetch_state_v2` | 29 | 8 | source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at |
| `indicators` | 19 | 4 | indicator_id, indicator_desc, species_id, indicator_units |
| `mla_indicators` | 19 | 4 | indicator_id, indicator_desc, species_id, indicator_units |
| `mla_report10_nlrs_slaughter` | 7,814 | 4 | result_date, contributor_state_id, species_id, slaughter_count |
| `mla_report1_exports` | 1,507 | 4 | result_date, country_desc, meat_type_group_desc, weight_amt |
| `mla_report3_slaughter_prod` | 5,730 | 6 | report_date, report_type, category, location_id, unit_of_measure, value_amt |
| `mla_report4_yardings` | 45,247 | 6 | report_date, category_desc, state_id, saleyard_id, tranx_type_id, head_count |
| `mla_report5_indicators_by_indicator` | 71,375 | 7 | calendar_date, species_id, indicator_id, indicator_desc, indicator_units, head_count, indicator_value |
| `mla_report6_indicators_by_saleyard` | 8,266,409 | 8 | calendar_date, species_id, saleyard_id, indicator_id, indicator_desc, indicator_units, head_count, indicator_value |
| `mla_report7_global_cattle` | 9,399 | 7 | indicator_date, species_id, country_code, indicator_desc, indicator_units, indicator_value, currency_code |
| `mla_report8_us_domestic` | 3,562 | 4 | indicator_name, indicator_date, indicator_units, indicator_value |
| `mla_report9_us_import` | 6,678 | 4 | indicator_name, indicator_date, indicator_units, indicator_value |
| `mla_reports_index` | 13 | 4 | name, endpoint, source, parameters_json |
| `mla_saleyards` | 107 | 4 | saleyard_id, saleyard_desc, state_id, nrmr_desc |
| `reports_index` | 13 | 3 | name, endpoint, parameter |
| `saleyards` | 107 | 4 | saleyard_id, saleyard_desc, state_id, nrmr_desc |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `fetch_state_v1_backup` (5,300 行)

| 列名             | 类型    | 非空 | 主键 | 样本值        |
| ---------------- | ------- | ---- | ---- | ------------- |
| `report_name`    | TEXT    | 否   | 是   | reports_index |
| `year`           | INTEGER | 否   | 是   | 0             |
| `chunk`          | TEXT    | 否   | 是   |               |
| `completed`      | INTEGER | 否   | 否   | 1             |
| `last_data_date` | TEXT    | 否   | 否   |               |

#### `fetch_state_v2` (29 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 是   | 是   | australia_mla       |
| `report_id`      | INTEGER | 是   | 是   | 1                   |
| `from_date`      | TEXT    | 否   | 是   | 2015-01-01          |
| `to_date`        | TEXT    | 否   | 是   | 2026-07-24          |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 1518                |
| `last_data_date` | TEXT    | 否   | 否   | 2026-06-01          |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-24 12:28:59 |

#### `indicators` (19 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                         |
| ----------------- | ---- | ---- | ---- | ------------------------------ |
| `indicator_id`    | REAL | 否   | 否   | 0.0                            |
| `indicator_desc`  | TEXT | 否   | 否   | Eastern Young Cattle Indicator |
| `species_id`      | TEXT | 否   | 否   | Cattle                         |
| `indicator_units` | TEXT | 否   | 否   | c/kg cwt                       |

#### `mla_indicators` (19 行)

| 列名              | 类型    | 非空 | 主键 | 样本值                         |
| ----------------- | ------- | ---- | ---- | ------------------------------ |
| `indicator_id`    | INTEGER | 否   | 是   | 0                              |
| `indicator_desc`  | TEXT    | 否   | 否   | Eastern Young Cattle Indicator |
| `species_id`      | TEXT    | 否   | 否   | Cattle                         |
| `indicator_units` | TEXT    | 否   | 否   | c/kg cwt                       |

#### `mla_report10_nlrs_slaughter` (7,814 行)

| 列名                   | 类型    | 非空 | 主键 | 样本值     |
| ---------------------- | ------- | ---- | ---- | ---------- |
| `result_date`          | TEXT    | 否   | 否   | 2020-10-16 |
| `contributor_state_id` | TEXT    | 否   | 否   | NSW        |
| `species_id`           | TEXT    | 否   | 否   | Cattle     |
| `slaughter_count`      | INTEGER | 否   | 否   | 5764       |

#### `mla_report1_exports` (1,507 行)

| 列名                   | 类型 | 非空 | 主键 | 样本值         |
| ---------------------- | ---- | ---- | ---- | -------------- |
| `result_date`          | TEXT | 否   | 否   | 2015-01-01     |
| `country_desc`         | TEXT | 否   | 否   | Usa East Coast |
| `meat_type_group_desc` | TEXT | 否   | 否   | Beef And Veal  |
| `weight_amt`           | REAL | 否   | 否   | 17662238.9229  |

#### `mla_report3_slaughter_prod` (5,730 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                |
| ----------------- | ---- | ---- | ---- | --------------------- |
| `report_date`     | TEXT | 否   | 否   | 2015-03-01            |
| `report_type`     | TEXT | 否   | 否   | Slaughter             |
| `category`        | TEXT | 否   | 否   | Cattle (Excl. Calves) |
| `location_id`     | TEXT | 否   | 否   | Tasmania              |
| `unit_of_measure` | TEXT | 否   | 否   | 000                   |
| `value_amt`       | REAL | 否   | 否   | 56.5                  |

#### `mla_report4_yardings` (45,247 行)

| 列名            | 类型    | 非空 | 主键 | 样本值 |
| --------------- | ------- | ---- | ---- | ------ |
| `report_date`   | TEXT    | 否   | 否   | NULL   |
| `category_desc` | TEXT    | 否   | 否   | Cattle |
| `state_id`      | TEXT    | 否   | 否   | SA     |
| `saleyard_id`   | TEXT    | 否   | 否   | ADP    |
| `tranx_type_id` | TEXT    | 否   | 否   | Prime  |
| `head_count`    | INTEGER | 否   | 否   | 88     |

#### `mla_report5_indicators_by_indicator` (71,375 行)

| 列名              | 类型    | 非空 | 主键 | 样本值                         |
| ----------------- | ------- | ---- | ---- | ------------------------------ |
| `calendar_date`   | TEXT    | 否   | 否   | 2015-01-05                     |
| `species_id`      | TEXT    | 否   | 否   | Cattle                         |
| `indicator_id`    | INTEGER | 否   | 否   | 0                              |
| `indicator_desc`  | TEXT    | 否   | 否   | Eastern Young Cattle Indicator |
| `indicator_units` | TEXT    | 否   | 否   | c/kg cwt                       |
| `head_count`      | TEXT    | 否   | 否   | 2670.0                         |
| `indicator_value` | REAL    | 否   | 否   | 378.7815844195                 |

#### `mla_report6_indicators_by_saleyard` (8,266,409 行)

| 列名              | 类型    | 非空 | 主键 | 样本值                         |
| ----------------- | ------- | ---- | ---- | ------------------------------ |
| `calendar_date`   | TEXT    | 否   | 否   | 2015-01-05                     |
| `species_id`      | TEXT    | 否   | 否   | Cattle                         |
| `saleyard_id`     | TEXT    | 否   | 否   | FOR                            |
| `indicator_id`    | INTEGER | 否   | 否   | 0                              |
| `indicator_desc`  | TEXT    | 否   | 否   | Eastern Young Cattle Indicator |
| `indicator_units` | TEXT    | 否   | 否   | c/kg cwt                       |
| `head_count`      | INTEGER | 否   | 否   | 392                            |
| `indicator_value` | REAL    | 否   | 否   | 382.0698                       |

#### `mla_report7_global_cattle` (9,399 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                          |
| ----------------- | ---- | ---- | ---- | ------------------------------- |
| `indicator_date`  | TEXT | 否   | 否   | 2015-01-05                      |
| `species_id`      | TEXT | 否   | 否   | Cattle                          |
| `country_code`    | TEXT | 否   | 否   | AUS                             |
| `indicator_desc`  | TEXT | 否   | 否   | National Feeder Steer Indicator |
| `indicator_units` | TEXT | 否   | 否   | c/kg lwt                        |
| `indicator_value` | REAL | 否   | 否   | 209.2558                        |
| `currency_code`   | TEXT | 否   | 否   | AUD                             |

#### `mla_report8_us_domestic` (3,562 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                                |
| ----------------- | ---- | ---- | ---- | ------------------------------------- |
| `indicator_name`  | TEXT | 否   | 否   | Breaker Cows, Carcass Price, 75% lean |
| `indicator_date`  | TEXT | 否   | 否   | 2015-01-02                            |
| `indicator_units` | TEXT | 否   | 否   | US c/lb cwt                           |
| `indicator_value` | REAL | 否   | 否   | 184.5                                 |

#### `mla_report9_us_import` (6,678 行)

| 列名              | 类型 | 非空 | 主键 | 样本值     |
| ----------------- | ---- | ---- | ---- | ---------- |
| `indicator_name`  | TEXT | 否   | 否   | 65CL Trim  |
| `indicator_date`  | TEXT | 否   | 否   | 2015-01-07 |
| `indicator_units` | TEXT | 否   | 否   | US c/lb    |
| `indicator_value` | REAL | 否   | 否   | 164.5      |

#### `mla_reports_index` (13 行)

| 列名              | 类型 | 非空 | 主键 | 样本值      |
| ----------------- | ---- | ---- | ---- | ----------- |
| `name`            | TEXT | 否   | 否   | Report list |
| `endpoint`        | TEXT | 否   | 否   | /report     |
| `source`          | TEXT | 否   | 否   | NULL        |
| `parameters_json` | TEXT | 否   | 否   | NULL        |

#### `mla_saleyards` (107 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                          |
| --------------- | ---- | ---- | ---- | ------------------------------- |
| `saleyard_id`   | TEXT | 否   | 是   | ADP                             |
| `saleyard_desc` | TEXT | 否   | 否   | SA Livestock Exchange           |
| `state_id`      | TEXT | 否   | 否   | SA                              |
| `nrmr_desc`     | TEXT | 否   | 否   | Adelaide and Mount Lofty Ranges |

#### `reports_index` (13 行)

| 列名        | 类型 | 非空 | 主键 | 样本值      |
| ----------- | ---- | ---- | ---- | ----------- |
| `name`      | TEXT | 否   | 否   | Report list |
| `endpoint`  | TEXT | 否   | 否   | /report     |
| `parameter` | TEXT | 否   | 否   | NULL        |

#### `saleyards` (107 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                          |
| --------------- | ---- | ---- | ---- | ------------------------------- |
| `saleyard_id`   | TEXT | 否   | 否   | ADP                             |
| `saleyard_desc` | TEXT | 否   | 否   | SA Livestock Exchange           |
| `state_id`      | TEXT | 否   | 否   | SA                              |
| `nrmr_desc`     | TEXT | 否   | 否   | Adelaide and Mount Lofty Ranges |

</details>

### 📦 cattle_new_zealand.db

- **数据源**: `new_zealand`
- **表数**: 3

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `fetch_state` | 2 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `nz_livestock` | 19,626 | 6 | livestock, area, year, value, unit, row_hash |
| `nz_weekly_slaughter` | 476 | 12 | id, season, week, category, type, area, lastperiod, thisperiod, periodchange, lastcumulative, thiscumulative, cumulativechange |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `fetch_state` (2 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | new_zealand         |
| `dataset`        | TEXT    | 否   | 是   | nz_livestock        |
| `slice_key`      | TEXT    | 否   | 是   | nz_livestock        |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 19626               |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-07 02:53:59 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

#### `nz_livestock` (19,626 行)

| 列名        | 类型 | 非空 | 主键 | 样本值                           |
| ----------- | ---- | ---- | ---- | -------------------------------- |
| `livestock` | TEXT | 否   | 否   | Total sheep                      |
| `area`      | TEXT | 否   | 否   | Manawatu-Wanganui                |
| `year`      | TEXT | 否   | 否   | As at June 30 1994               |
| `value`     | REAL | 否   | 否   | 7458218.0                        |
| `unit`      | TEXT | 否   | 否   |                                  |
| `row_hash`  | TEXT | 否   | 是   | 10a491abd68fe4aacaeffe9e6a377777 |

#### `nz_weekly_slaughter` (476 行)

| 列名               | 类型 | 非空 | 主键 | 样本值    |
| ------------------ | ---- | ---- | ---- | --------- |
| `id`               | INT  | 否   | 否   | 1         |
| `season`           | TEXT | 否   | 否   | 2025-2026 |
| `week`             | TEXT | 否   | 否   | 15        |
| `category`         | TEXT | 否   | 否   | Main      |
| `type`             | TEXT | 否   | 否   | Lamb      |
| `area`             | TEXT | 否   | 否   | North     |
| `lastperiod`       | TEXT | 否   | 否   | 248190    |
| `thisperiod`       | TEXT | 否   | 否   | 258863    |
| `periodchange`     | TEXT | 否   | 否   | 4.3       |
| `lastcumulative`   | TEXT | 否   | 否   | 2560418   |
| `thiscumulative`   | TEXT | 否   | 否   | 2443085   |
| `cumulativechange` | TEXT | 否   | 否   | -4.6      |

</details>

### 📦 cattle_paraguay.db

- **数据源**: `paraguay`
- **表数**: 3

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 1 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `paraguay_exports` | 103 | 7 | id, date, destination, product, value_usd, quantity_kg, inserted_at |
| `paraguay_slaughter` | 96 | 7 | id, date, species, category, head_count, carcass_weight_kg, inserted_at |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (1 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2025-12-01          |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-08-01 07:17:02 |
| `last_date`     | TEXT    | 否   | 否   | paraguay_senacsa    |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | 0                   |
| `updated_at`    | TEXT    | 是   | 否   | 2026-08-01 07:17:02 |

#### `paraguay_exports` (103 行)

| 列名          | 类型    | 非空 | 主键 | 样本值              |
| ------------- | ------- | ---- | ---- | ------------------- |
| `id`          | INTEGER | 否   | 是   | 1                   |
| `date`        | TEXT    | 是   | 否   | 2018-01-01          |
| `destination` | TEXT    | 是   | 否   | Chile               |
| `product`     | TEXT    | 是   | 否   | Beef                |
| `value_usd`   | REAL    | 否   | 否   | 165497040.0         |
| `quantity_kg` | REAL    | 否   | 否   | 27042000.0          |
| `inserted_at` | TEXT    | 是   | 否   | 2026-07-22 16:11:21 |

#### `paraguay_slaughter` (96 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `date`              | TEXT    | 是   | 否   | 2018-01-01          |
| `species`           | TEXT    | 是   | 否   | Cattle              |
| `category`          | TEXT    | 是   | 否   | All                 |
| `head_count`        | INTEGER | 否   | 否   | 144507              |
| `carcass_weight_kg` | REAL    | 否   | 否   | 315.3               |
| `inserted_at`       | TEXT    | 是   | 否   | 2026-07-22 16:12:16 |

</details>

### 📦 cattle_south_africa.db

- **数据源**: `south_africa`
- **表数**: 3

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_fetch_state` | 1 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `south_africa_exports` | 105 | 7 | id, date, destination, product, value_zar, quantity_kg, inserted_at |
| `south_africa_slaughter` | 96 | 8 | id, date, province, species, category, head_count, carcass_weight_kg, inserted_at |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_fetch_state` (1 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2025-12-01          |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-08-01 07:16:54 |
| `last_date`     | TEXT    | 否   | 否   | south_africa_daff   |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | 0                   |
| `updated_at`    | TEXT    | 是   | 否   | 2026-08-01 07:16:54 |

#### `south_africa_exports` (105 行)

| 列名          | 类型    | 非空 | 主键 | 样本值              |
| ------------- | ------- | ---- | ---- | ------------------- |
| `id`          | INTEGER | 否   | 是   | 1                   |
| `date`        | TEXT    | 是   | 否   | 2018-01-01          |
| `destination` | TEXT    | 是   | 否   | China               |
| `product`     | TEXT    | 是   | 否   | Beef                |
| `value_zar`   | REAL    | 否   | 否   | 14259500.0          |
| `quantity_kg` | REAL    | 否   | 否   | 3002000.0           |
| `inserted_at` | TEXT    | 是   | 否   | 2026-07-22 16:11:21 |

#### `south_africa_slaughter` (96 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 1                   |
| `date`              | TEXT    | 是   | 否   | 2018-01-01          |
| `province`          | TEXT    | 是   | 否   | National            |
| `species`           | TEXT    | 是   | 否   | Cattle              |
| `category`          | TEXT    | 是   | 否   | All                 |
| `head_count`        | INTEGER | 否   | 否   | 203740              |
| `carcass_weight_kg` | REAL    | 否   | 否   | 318.1               |
| `inserted_at`       | TEXT    | 是   | 否   | 2026-07-22 16:12:16 |

</details>

### 📦 cattle_uk.db

- **数据源**: `uk`
- **表数**: 4

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `fetch_state` | 5 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `uk_deadweight_prices` | 123,737 | 10 | id, date, breed, europ_grade, region, freq, price_p_per_kg, head_count, source_file, created_at |
| `uk_retail_prices` | 2,658 | 7 | id, date, cut_name, freq, price_gbp_per_kg, source_file, created_at |
| `uk_slaughterings` | 8,495 | 9 | id, date, category, region, data_type, head_count, production_kt, source_file, created_at |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `fetch_state` (5 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | uk_ahdb             |
| `dataset`        | TEXT    | 否   | 是   | weekly_deadweight   |
| `slice_key`      | TEXT    | 否   | 是   | latest              |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 123737              |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-13 08:48:46 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

#### `uk_deadweight_prices` (123,737 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `id`             | INTEGER | 否   | 是   | 1                   |
| `date`           | TEXT    | 是   | 否   | 2019-01-05          |
| `breed`          | TEXT    | 是   | 否   | STEER               |
| `europ_grade`    | TEXT    | 是   | 否   | ALL                 |
| `region`         | TEXT    | 是   | 否   | STH                 |
| `freq`           | TEXT    | 是   | 否   | weekly              |
| `price_p_per_kg` | REAL    | 否   | 否   | 346.9               |
| `head_count`     | INTEGER | 否   | 否   | 2130                |
| `source_file`    | TEXT    | 否   | 否   | weekly_deadweight   |
| `created_at`     | TEXT    | 否   | 否   | 2026-07-13 08:48:45 |

#### `uk_retail_prices` (2,658 行)

| 列名               | 类型    | 非空 | 主键 | 样本值              |
| ------------------ | ------- | ---- | ---- | ------------------- |
| `id`               | INTEGER | 否   | 是   | 1                   |
| `date`             | TEXT    | 是   | 否   | 2019-09-07          |
| `cut_name`         | TEXT    | 是   | 否   | Beef roasting joint |
| `freq`             | TEXT    | 是   | 否   | weekly              |
| `price_gbp_per_kg` | REAL    | 否   | 否   | 913.8349104729192   |
| `source_file`      | TEXT    | 否   | 否   | supermarket_prices  |
| `created_at`       | TEXT    | 否   | 否   | 2026-07-13 08:52:31 |

#### `uk_slaughterings` (8,495 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `id`            | INTEGER | 否   | 是   | 9                   |
| `date`          | TEXT    | 是   | 否   | 2006-01-01          |
| `category`      | TEXT    | 是   | 否   | HEIFER              |
| `region`        | TEXT    | 是   | 否   | UK                  |
| `data_type`     | TEXT    | 是   | 否   | slaughter           |
| `head_count`    | INTEGER | 否   | 否   | 85768               |
| `production_kt` | REAL    | 否   | 否   | NULL                |
| `source_file`   | TEXT    | 否   | 否   | uk_slaughterings    |
| `created_at`    | TEXT    | 否   | 否   | 2026-07-13 08:52:25 |

</details>

### 📦 cattle_uruguay.db

- **数据源**: `uruguay`
- **表数**: 29

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `fetch_state` | 28 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `inac_annual_slaughter_faenaxdpto_1991_al_2000` | 763 | 8 | id, year, department, category, dentition, head_count, datasource, dataset |
| `inac_annual_slaughter_faenaxdpto_2001` | 174 | 8 | id, year, department, category, dentition, head_count, datasource, dataset |
| `inac_annual_slaughter_faenaxdpto_2002_en_adelante` | 4,104 | 8 | id, year, department, category, dentition, head_count, datasource, dataset |
| `inac_annual_slaughter_tabla_din_mica_1` | 75 | 28 | id, col, col_1, col_2, col_3, col_4, col_5, col_6, col_7, col_8, col_9, col_10, col_11, col_12, col_13, col_14, col_15, col_16, col_17, col_18, col_19, col_20, col_21, col_22, col_23, col_24, datasource, dataset |
| `inac_annual_slaughter_tabla_din_mica_2` | 50 | 18 | id, col, col_1, col_2, col_3, col_4, col_5, col_6, col_7, col_8, col_9, col_10, col_11, col_12, col_13, col_14, datasource, dataset |
| `inac_exportacion_destino` | 6,603 | 9 | id, year, month, pais, value, source_file, imported_at, datasource, dataset |
| `inac_exportacion_evolucion` | 24 | 10 | id, ano, mes, bovinos_usd_mil, ovinos_usd_mil, otros_usd_mil, total_usd_mil, scraped_at, datasource, dataset |
| `inac_exportacion_exportador` | 8,077 | 10 | id, year, month, exporter, usd_mensual, usd_acumulado, source_file, imported_at, datasource, dataset |
| `inac_exportacion_mercados` | 3,247 | 10 | id, year, month, mercado, valor, value, source_file, imported_at, datasource, dataset |
| `inac_exportacion_producto` | 524 | 13 | id, year, month, n1, n2, n3, n4, usd_mil, peso_ton, source_file, imported_at, datasource, dataset |
| `inac_faena_bovinos_mensual` | 185 | 14 | year, month, novillos, vacas, terneros, toros, total, novillos_py, vacas_py, terneros_py, toros_py, total_py, datasource, dataset |
| `inac_faena_edad` | 140 | 10 | year, month, categoria, novillo_dl, novillo_2_4d, novillo_6d, novillo_8d, subtotal, datasource, dataset |
| `inac_faena_especie` | 925 | 7 | year, month, categoria, cabezas, cabezas_py, datasource, dataset |
| `inac_faena_establecimiento` | 5,939 | 10 | year, month, establecimiento, novillos, vacas, terneros, toros, total, datasource, dataset |
| `inac_faena_establecimiento_mes` | 5,422 | 6 | year, month, establecimiento, cabezas, datasource, dataset |
| `inac_faena_peso_categoria` | 740 | 11 | year, month, categoria, kg_pie, kg_4ta, rendimiento, kg_pie_py, kg_4ta_py, rendimiento_py, datasource, dataset |
| `inac_faena_peso_especie` | 185 | 11 | year, month, especie, kg_pie, kg_4ta, rendimiento, kg_pie_py, kg_4ta_py, rendimiento_py, datasource, dataset |
| `inac_monthly_slaughter_serie_faena` | 8,347 | 12 | id, year, month, establishment, novillos, vaquillona, vacas, terneros, toros, total, datasource, dataset |
| `inac_monthly_slaughter_tabla_din_mica_1` | 18 | 19 | id, col, col_1, col_2, col_3, col_4, col_5, col_6, col_7, col_8, col_9, col_10, col_11, col_12, col_13, col_14, col_15, datasource, dataset |
| `inac_monthly_slaughter_tabla_din_mica_2` | 52 | 19 | id, col, col_1, col_2, col_3, col_4, col_5, col_6, col_7, col_8, col_9, col_10, col_11, col_12, col_13, col_14, col_15, datasource, dataset |
| `inac_monthly_weights_bovinos` | 2,982 | 10 | id, year, month, category, live_weight_kg, hook_weight_kg, yield_pct, parse_artifact, datasource, dataset |
| `inac_monthly_weights_tabla_din_mica` | 19 | 7 | id, col, col_1, col_2, col_3, datasource, dataset |
| `inac_precios` | 2,371 | 12 | id, categoria, tipo_precio, year, month, value, prev_year_value, variacion_pct, source_year, scraped_at, datasource, dataset |
| `inac_precios_meta` | 1 | 4 | key, value, datasource, dataset |
| `inac_weekly_dressing_dcp3_bdd` | 30,946 | 18 | id, start_date, end_date, week_number, year, quarter, month, category, establishment, head_count, live_weight, weight_3rd, weight_4th, yield_3rd, yield_4th, datasource_info, datasource, dataset |
| `inac_weekly_dressing_grafico` | 66 | 9 | id, row_label, value_1, value_2, value_3, value_4, value_5, datasource, dataset |
| `inac_weekly_slaughter_bovinos` | 1,126 | 11 | id, start_date, end_date, novillos, vacas, vaquillonas, terneros, toros, total, datasource, dataset |
| `inac_weekly_slaughter_ovinos` | 1,126 | 11 | id, start_date, end_date, borregos, capones, carneros, corderos, ovejas, total, datasource, dataset |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `fetch_state` (28 行)

| 列名             | 类型    | 非空 | 主键 | 样本值                        |
| ---------------- | ------- | ---- | ---- | ----------------------------- |
| `source`         | TEXT    | 否   | 是   | uruguay                       |
| `dataset`        | TEXT    | 否   | 是   | inac_weekly_slaughter_bovinos |
| `slice_key`      | TEXT    | 否   | 是   | weekly_slaughter_bovinos      |
| `completed`      | INTEGER | 否   | 否   | 1                             |
| `row_count`      | INTEGER | 否   | 否   | 1126                          |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-07 02:53:59           |
| `last_data_date` | TEXT    | 否   | 否   |                               |

#### `inac_annual_slaughter_faenaxdpto_1991_al_2000` (763 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                  |
| `year`       | TEXT    | 否   | 否   | FAENA HABILITADA DE BOVINOS POR CATEGORIA Y EDAD S |
| `department` | TEXT    | 否   | 否   |                                                    |
| `category`   | TEXT    | 否   | 否   |                                                    |
| `dentition`  | TEXT    | 否   | 否   |                                                    |
| `head_count` | TEXT    | 否   | 否   |                                                    |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`    | TEXT    | 否   | 否   | inac                                               |

#### `inac_annual_slaughter_faenaxdpto_2001` (174 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                  |
| `year`       | TEXT    | 否   | 否   | FAENA HABILITADA DE BOVINOS POR CATEGORIA Y EDAD S |
| `department` | TEXT    | 否   | 否   |                                                    |
| `category`   | TEXT    | 否   | 否   |                                                    |
| `dentition`  | TEXT    | 否   | 否   |                                                    |
| `head_count` | TEXT    | 否   | 否   |                                                    |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`    | TEXT    | 否   | 否   | inac                                               |

#### `inac_annual_slaughter_faenaxdpto_2002_en_adelante` (4,104 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                  |
| `year`       | TEXT    | 否   | 否   | FAENA HABILITADA DE BOVINOS POR CATEGORIA Y EDAD S |
| `department` | TEXT    | 否   | 否   |                                                    |
| `category`   | TEXT    | 否   | 否   |                                                    |
| `dentition`  | TEXT    | 否   | 否   |                                                    |
| `head_count` | TEXT    | 否   | 否   |                                                    |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`    | TEXT    | 否   | 否   | inac                                               |

#### `inac_annual_slaughter_tabla_din_mica_1` (75 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                  |
| `col`        | TEXT    | 否   | 否   | FAENA HABILITADA DE BOVINOS POR CATEGORIA SEGÚN DE |
| `col_1`      | TEXT    | 否   | 否   |                                                    |
| `col_2`      | TEXT    | 否   | 否   |                                                    |
| `col_3`      | TEXT    | 否   | 否   |                                                    |
| `col_4`      | TEXT    | 否   | 否   |                                                    |
| `col_5`      | TEXT    | 否   | 否   |                                                    |
| `col_6`      | TEXT    | 否   | 否   |                                                    |
| `col_7`      | TEXT    | 否   | 否   |                                                    |
| `col_8`      | TEXT    | 否   | 否   |                                                    |
| `col_9`      | TEXT    | 否   | 否   |                                                    |
| `col_10`     | TEXT    | 否   | 否   |                                                    |
| `col_11`     | TEXT    | 否   | 否   |                                                    |
| `col_12`     | TEXT    | 否   | 否   |                                                    |
| `col_13`     | TEXT    | 否   | 否   |                                                    |
| `col_14`     | TEXT    | 否   | 否   |                                                    |
| `col_15`     | TEXT    | 否   | 否   |                                                    |
| `col_16`     | TEXT    | 否   | 否   |                                                    |
| `col_17`     | TEXT    | 否   | 否   |                                                    |
| `col_18`     | TEXT    | 否   | 否   |                                                    |
| `col_19`     | TEXT    | 否   | 否   |                                                    |
| `col_20`     | TEXT    | 否   | 否   |                                                    |
| `col_21`     | TEXT    | 否   | 否   |                                                    |
| `col_22`     | TEXT    | 否   | 否   |                                                    |
| `col_23`     | TEXT    | 否   | 否   |                                                    |
| `col_24`     | TEXT    | 否   | 否   |                                                    |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`    | TEXT    | 否   | 否   | inac                                               |

#### `inac_annual_slaughter_tabla_din_mica_2` (50 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                  |
| `col`        | TEXT    | 否   | 否   | FAENA HABILITADA DE BOVINOS POR CATEGORIA SEGÚN DE |
| `col_1`      | TEXT    | 否   | 否   |                                                    |
| `col_2`      | TEXT    | 否   | 否   |                                                    |
| `col_3`      | TEXT    | 否   | 否   |                                                    |
| `col_4`      | TEXT    | 否   | 否   |                                                    |
| `col_5`      | TEXT    | 否   | 否   |                                                    |
| `col_6`      | TEXT    | 否   | 否   |                                                    |
| `col_7`      | TEXT    | 否   | 否   |                                                    |
| `col_8`      | TEXT    | 否   | 否   |                                                    |
| `col_9`      | TEXT    | 否   | 否   |                                                    |
| `col_10`     | TEXT    | 否   | 否   |                                                    |
| `col_11`     | TEXT    | 否   | 否   |                                                    |
| `col_12`     | TEXT    | 否   | 否   |                                                    |
| `col_13`     | TEXT    | 否   | 否   |                                                    |
| `col_14`     | TEXT    | 否   | 否   |                                                    |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`    | TEXT    | 否   | 否   | inac                                               |

#### `inac_exportacion_destino` (6,603 行)

| 列名          | 类型    | 非空 | 主键 | 样本值                   |
| ------------- | ------- | ---- | ---- | ------------------------ |
| `id`          | INTEGER | 否   | 是   | 163                      |
| `year`        | INTEGER | 是   | 否   | 2011                     |
| `month`       | INTEGER | 是   | 否   | 5                        |
| `pais`        | TEXT    | 是   | 否   | FEDERACION RUSA          |
| `value`       | REAL    | 否   | 否   | 30.809                   |
| `source_file` | TEXT    | 否   | 否   | expo_destino_2011_05.xls |
| `imported_at` | TEXT    | 否   | 否   | 2026-07-04 14:20:51      |
| `datasource`  | TEXT    | 否   | 否   | INAC_Uruguay             |
| `dataset`     | TEXT    | 否   | 否   | inac_expo                |

#### `inac_exportacion_evolucion` (24 行)

| 列名              | 类型    | 非空 | 主键 | 样本值              |
| ----------------- | ------- | ---- | ---- | ------------------- |
| `id`              | INTEGER | 否   | 是   | 23                  |
| `ano`             | INTEGER | 是   | 否   | 2026                |
| `mes`             | INTEGER | 是   | 否   | 12                  |
| `bovinos_usd_mil` | REAL    | 否   | 否   | 0.0                 |
| `ovinos_usd_mil`  | REAL    | 否   | 否   | 0.0                 |
| `otros_usd_mil`   | REAL    | 否   | 否   | 0.0                 |
| `total_usd_mil`   | REAL    | 否   | 否   | 0.0                 |
| `scraped_at`      | TEXT    | 是   | 否   | 2026-07-04 17:51:49 |
| `datasource`      | TEXT    | 否   | 否   | INAC_Uruguay        |
| `dataset`         | TEXT    | 否   | 否   | inac_expo           |

#### `inac_exportacion_exportador` (8,077 行)

| 列名            | 类型    | 非空 | 主键 | 样本值                      |
| --------------- | ------- | ---- | ---- | --------------------------- |
| `id`            | INTEGER | 否   | 是   | 182                         |
| `year`          | INTEGER | 是   | 否   | 2011                        |
| `month`         | INTEGER | 是   | 否   | 1                           |
| `exporter`      | TEXT    | 是   | 否   | FRIGORIFICO CANELONES S A   |
| `usd_mensual`   | REAL    | 否   | 否   | 11.652                      |
| `usd_acumulado` | REAL    | 否   | 否   | 0.0                         |
| `source_file`   | TEXT    | 否   | 否   | expo_exportador_2011_01.xls |
| `imported_at`   | TEXT    | 否   | 否   | 2026-07-04 14:03:08         |
| `datasource`    | TEXT    | 否   | 否   | INAC_Uruguay                |
| `dataset`       | TEXT    | 否   | 否   | inac_expo                   |

#### `inac_exportacion_mercados` (3,247 行)

| 列名          | 类型    | 非空 | 主键 | 样本值                            |
| ------------- | ------- | ---- | ---- | --------------------------------- |
| `id`          | INTEGER | 否   | 是   | 215                               |
| `year`        | INTEGER | 是   | 否   | 2011                              |
| `month`       | INTEGER | 是   | 否   | 1                                 |
| `mercado`     | TEXT    | 是   | 否   | ASIA                              |
| `valor`       | TEXT    | 是   | 否   | dolares                           |
| `value`       | REAL    | 否   | 否   | 18.451                            |
| `source_file` | TEXT    | 否   | 否   | expo_mercados_2012_01_dolares.xls |
| `imported_at` | TEXT    | 否   | 否   | 2026-07-04 14:29:42               |
| `datasource`  | TEXT    | 否   | 否   | INAC_Uruguay                      |
| `dataset`     | TEXT    | 否   | 否   | inac_expo                         |

#### `inac_exportacion_producto` (524 行)

| 列名          | 类型    | 非空 | 主键 | 样本值                    |
| ------------- | ------- | ---- | ---- | ------------------------- |
| `id`          | INTEGER | 否   | 是   | 1                         |
| `year`        | INTEGER | 是   | 否   | 2024                      |
| `month`       | INTEGER | 是   | 否   | 1                         |
| `n1`          | TEXT    | 否   | 否   | Carne bovina              |
| `n2`          | TEXT    | 否   | 否   | NULL                      |
| `n3`          | TEXT    | 否   | 否   | NULL                      |
| `n4`          | TEXT    | 否   | 否   | NULL                      |
| `usd_mil`     | REAL    | 否   | 否   | 166730.0                  |
| `peso_ton`    | REAL    | 否   | 否   | 31001.0                   |
| `source_file` | TEXT    | 否   | 否   | expo_producto_2024_01.xls |
| `imported_at` | TEXT    | 否   | 否   | 2026-07-04 12:04:20       |
| `datasource`  | TEXT    | 否   | 否   | INAC_Uruguay              |
| `dataset`     | TEXT    | 否   | 否   | inac_expo                 |

#### `inac_faena_bovinos_mensual` (185 行)

| 列名          | 类型    | 非空 | 主键 | 样本值       |
| ------------- | ------- | ---- | ---- | ------------ |
| `year`        | INTEGER | 否   | 否   | 2026         |
| `month`       | INTEGER | 否   | 否   | 1            |
| `novillos`    | INTEGER | 否   | 否   | 83159        |
| `vacas`       | INTEGER | 否   | 否   | 96872        |
| `terneros`    | INTEGER | 否   | 否   | 461          |
| `toros`       | INTEGER | 否   | 否   | 2475         |
| `total`       | INTEGER | 否   | 否   | 182967       |
| `novillos_py` | INTEGER | 否   | 否   | NULL         |
| `vacas_py`    | INTEGER | 否   | 否   | NULL         |
| `terneros_py` | INTEGER | 否   | 否   | NULL         |
| `toros_py`    | INTEGER | 否   | 否   | NULL         |
| `total_py`    | INTEGER | 否   | 否   | NULL         |
| `datasource`  | TEXT    | 否   | 否   | INAC_Uruguay |
| `dataset`     | TEXT    | 否   | 否   | inac_faena   |

#### `inac_faena_edad` (140 行)

| 列名           | 类型    | 非空 | 主键 | 样本值       |
| -------------- | ------- | ---- | ---- | ------------ |
| `year`         | INTEGER | 否   | 否   | 2011         |
| `month`        | INTEGER | 否   | 否   | 1            |
| `categoria`    | TEXT    | 否   | 否   | Novillos     |
| `novillo_dl`   | INTEGER | 否   | 否   | 3335         |
| `novillo_2_4d` | INTEGER | 否   | 否   | 33434        |
| `novillo_6d`   | INTEGER | 否   | 否   | 12244        |
| `novillo_8d`   | INTEGER | 否   | 否   | 28739        |
| `subtotal`     | INTEGER | 否   | 否   | 77752        |
| `datasource`   | TEXT    | 否   | 否   | INAC_Uruguay |
| `dataset`      | TEXT    | 否   | 否   | inac_faena   |

#### `inac_faena_especie` (925 行)

| 列名         | 类型    | 非空 | 主键 | 样本值       |
| ------------ | ------- | ---- | ---- | ------------ |
| `year`       | INTEGER | 否   | 否   | 2026         |
| `month`      | INTEGER | 否   | 否   | 1            |
| `categoria`  | TEXT    | 否   | 否   | Todas        |
| `cabezas`    | INTEGER | 否   | 否   | 182967       |
| `cabezas_py` | INTEGER | 否   | 否   | 0            |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay |
| `dataset`    | TEXT    | 否   | 否   | inac_faena   |

#### `inac_faena_establecimiento` (5,939 行)

| 列名              | 类型    | 非空 | 主键 | 样本值                    |
| ----------------- | ------- | ---- | ---- | ------------------------- |
| `year`            | INTEGER | 否   | 否   | 2011                      |
| `month`           | INTEGER | 否   | 否   | 1                         |
| `establecimiento` | TEXT    | 否   | 否   | FRIGORIFICO CANELONES S A |
| `novillos`        | INTEGER | 否   | 否   | 8017                      |
| `vacas`           | INTEGER | 否   | 否   | 8689                      |
| `terneros`        | INTEGER | 否   | 否   | 0                         |
| `toros`           | INTEGER | 否   | 否   | 184                       |
| `total`           | INTEGER | 否   | 否   | 16890                     |
| `datasource`      | TEXT    | 否   | 否   | INAC_Uruguay              |
| `dataset`         | TEXT    | 否   | 否   | inac_faena                |

#### `inac_faena_establecimiento_mes` (5,422 行)

| 列名              | 类型    | 非空 | 主键 | 样本值                     |
| ----------------- | ------- | ---- | ---- | -------------------------- |
| `year`            | INTEGER | 否   | 否   | 2026                       |
| `month`           | INTEGER | 否   | 否   | 1                          |
| `establecimiento` | TEXT    | 否   | 否   | FRIGORIFICO TACUAREMBO S A |
| `cabezas`         | INTEGER | 否   | 否   | 23565                      |
| `datasource`      | TEXT    | 否   | 否   | INAC_Uruguay               |
| `dataset`         | TEXT    | 否   | 否   | inac_faena                 |

#### `inac_faena_peso_categoria` (740 行)

| 列名             | 类型    | 非空 | 主键 | 样本值       |
| ---------------- | ------- | ---- | ---- | ------------ |
| `year`           | INTEGER | 否   | 否   | 2011         |
| `month`          | INTEGER | 否   | 否   | 1            |
| `categoria`      | TEXT    | 否   | 否   | Novillos     |
| `kg_pie`         | REAL    | 否   | 否   | 492.3        |
| `kg_4ta`         | REAL    | 否   | 否   | 255.8        |
| `rendimiento`    | REAL    | 否   | 否   | 51.96        |
| `kg_pie_py`      | REAL    | 否   | 否   | 494.7        |
| `kg_4ta_py`      | REAL    | 否   | 否   | 261.7        |
| `rendimiento_py` | REAL    | 否   | 否   | 52.89        |
| `datasource`     | TEXT    | 否   | 否   | INAC_Uruguay |
| `dataset`        | TEXT    | 否   | 否   | inac_faena   |

#### `inac_faena_peso_especie` (185 行)

| 列名             | 类型    | 非空 | 主键 | 样本值       |
| ---------------- | ------- | ---- | ---- | ------------ |
| `year`           | INTEGER | 否   | 否   | 2011         |
| `month`          | INTEGER | 否   | 否   | 1            |
| `especie`        | TEXT    | 否   | 否   | Bovinos      |
| `kg_pie`         | REAL    | 否   | 否   | 453.3        |
| `kg_4ta`         | REAL    | 否   | 否   | 228.5        |
| `rendimiento`    | REAL    | 否   | 否   | 50.4         |
| `kg_pie_py`      | REAL    | 否   | 否   | 454.3        |
| `kg_4ta_py`      | REAL    | 否   | 否   | 231.9        |
| `rendimiento_py` | REAL    | 否   | 否   | 51.05        |
| `datasource`     | TEXT    | 否   | 否   | INAC_Uruguay |
| `dataset`        | TEXT    | 否   | 否   | inac_faena   |

#### `inac_monthly_slaughter_serie_faena` (8,347 行)

| 列名            | 类型    | 非空 | 主键 | 样本值                                             |
| --------------- | ------- | ---- | ---- | -------------------------------------------------- |
| `id`            | INTEGER | 否   | 是   | 1                                                  |
| `year`          | TEXT    | 否   | 否   | FAENA DE BOVINOS POR MES POR ESTABLECIMIENTO HABIL |
| `month`         | TEXT    | 否   | 否   |                                                    |
| `establishment` | TEXT    | 否   | 否   |                                                    |
| `novillos`      | TEXT    | 否   | 否   |                                                    |
| `vaquillona`    | TEXT    | 否   | 否   |                                                    |
| `vacas`         | TEXT    | 否   | 否   |                                                    |
| `terneros`      | TEXT    | 否   | 否   |                                                    |
| `toros`         | TEXT    | 否   | 否   |                                                    |
| `total`         | TEXT    | 否   | 否   |                                                    |
| `datasource`    | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`       | TEXT    | 否   | 否   | inac                                               |

#### `inac_monthly_slaughter_tabla_din_mica_1` (18 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                            |
| ------------ | ------- | ---- | ---- | ------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                 |
| `col`        | TEXT    | 否   | 否   | TABLA DINAMICA - EVOLUCION MENSUAL DE LA FAENA DE |
| `col_1`      | TEXT    | 否   | 否   |                                                   |
| `col_2`      | TEXT    | 否   | 否   |                                                   |
| `col_3`      | TEXT    | 否   | 否   |                                                   |
| `col_4`      | TEXT    | 否   | 否   |                                                   |
| `col_5`      | TEXT    | 否   | 否   |                                                   |
| `col_6`      | TEXT    | 否   | 否   |                                                   |
| `col_7`      | TEXT    | 否   | 否   |                                                   |
| `col_8`      | TEXT    | 否   | 否   |                                                   |
| `col_9`      | TEXT    | 否   | 否   |                                                   |
| `col_10`     | TEXT    | 否   | 否   |                                                   |
| `col_11`     | TEXT    | 否   | 否   |                                                   |
| `col_12`     | TEXT    | 否   | 否   |                                                   |
| `col_13`     | TEXT    | 否   | 否   |                                                   |
| `col_14`     | TEXT    | 否   | 否   |                                                   |
| `col_15`     | TEXT    | 否   | 否   |                                                   |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                      |
| `dataset`    | TEXT    | 否   | 否   | inac                                              |

#### `inac_monthly_slaughter_tabla_din_mica_2` (52 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                  |
| `col`        | TEXT    | 否   | 否   | TABLA DINAMICA - EVOLUCION ANUAL DE LA FAENA DE BO |
| `col_1`      | TEXT    | 否   | 否   |                                                    |
| `col_2`      | TEXT    | 否   | 否   |                                                    |
| `col_3`      | TEXT    | 否   | 否   |                                                    |
| `col_4`      | TEXT    | 否   | 否   |                                                    |
| `col_5`      | TEXT    | 否   | 否   |                                                    |
| `col_6`      | TEXT    | 否   | 否   |                                                    |
| `col_7`      | TEXT    | 否   | 否   |                                                    |
| `col_8`      | TEXT    | 否   | 否   |                                                    |
| `col_9`      | TEXT    | 否   | 否   |                                                    |
| `col_10`     | TEXT    | 否   | 否   |                                                    |
| `col_11`     | TEXT    | 否   | 否   |                                                    |
| `col_12`     | TEXT    | 否   | 否   |                                                    |
| `col_13`     | TEXT    | 否   | 否   |                                                    |
| `col_14`     | TEXT    | 否   | 否   |                                                    |
| `col_15`     | TEXT    | 否   | 否   |                                                    |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`    | TEXT    | 否   | 否   | inac                                               |

#### `inac_monthly_weights_bovinos` (2,982 行)

| 列名             | 类型    | 非空 | 主键 | 样本值                                            |
| ---------------- | ------- | ---- | ---- | ------------------------------------------------- |
| `id`             | INTEGER | 否   | 是   | 1                                                 |
| `year`           | TEXT    | 否   | 否   | EVOLUCION MENSUAL DE PESO PROMEDIO DE BOVINOS POR |
| `month`          | TEXT    | 否   | 否   |                                                   |
| `category`       | TEXT    | 否   | 否   |                                                   |
| `live_weight_kg` | TEXT    | 否   | 否   |                                                   |
| `hook_weight_kg` | TEXT    | 否   | 否   |                                                   |
| `yield_pct`      | TEXT    | 否   | 否   |                                                   |
| `parse_artifact` | TEXT    | 否   | 否   |                                                   |
| `datasource`     | TEXT    | 否   | 否   | INAC_Uruguay                                      |
| `dataset`        | TEXT    | 否   | 否   | inac                                              |

#### `inac_monthly_weights_tabla_din_mica` (19 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                            |
| ------------ | ------- | ---- | ---- | ------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                 |
| `col`        | TEXT    | 否   | 否   | EVOLUCION MENSUAL DE PESO PROMEDIO DE BOVINOS POR |
| `col_1`      | TEXT    | 否   | 否   |                                                   |
| `col_2`      | TEXT    | 否   | 否   |                                                   |
| `col_3`      | TEXT    | 否   | 否   |                                                   |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                      |
| `dataset`    | TEXT    | 否   | 否   | inac                                              |

#### `inac_precios` (2,371 行)

| 列名              | 类型    | 非空 | 主键 | 样本值              |
| ----------------- | ------- | ---- | ---- | ------------------- |
| `id`              | INTEGER | 否   | 是   | 1                   |
| `categoria`       | TEXT    | 是   | 否   | Novillos gordos     |
| `tipo_precio`     | TEXT    | 是   | 否   | En pie              |
| `year`            | INTEGER | 是   | 否   | 2025                |
| `month`           | INTEGER | 是   | 否   | 1                   |
| `value`           | REAL    | 否   | 否   | 2.277               |
| `prev_year_value` | REAL    | 否   | 否   | 1.953               |
| `variacion_pct`   | TEXT    | 否   | 否   | 16,59%              |
| `source_year`     | INTEGER | 是   | 否   | 2025                |
| `scraped_at`      | TEXT    | 是   | 否   | 2026-07-04 16:50:16 |
| `datasource`      | TEXT    | 否   | 否   | INAC_Uruguay        |
| `dataset`         | TEXT    | 否   | 否   | inac                |

#### `inac_precios_meta` (1 行)

| 列名         | 类型 | 非空 | 主键 | 样本值              |
| ------------ | ---- | ---- | ---- | ------------------- |
| `key`        | TEXT | 否   | 是   | last_scrape         |
| `value`      | TEXT | 否   | 否   | 2026-07-04 16:50:16 |
| `datasource` | TEXT | 否   | 否   | INAC_Uruguay        |
| `dataset`    | TEXT | 否   | 否   | inac                |

#### `inac_weekly_dressing_dcp3_bdd` (30,946 行)

| 列名              | 类型    | 非空 | 主键 | 样本值                        |
| ----------------- | ------- | ---- | ---- | ----------------------------- |
| `id`              | INTEGER | 否   | 是   | 1                             |
| `start_date`      | TEXT    | 否   | 否   |                               |
| `end_date`        | TEXT    | 否   | 否   |                               |
| `week_number`     | TEXT    | 否   | 否   |                               |
| `year`            | TEXT    | 否   | 否   |                               |
| `quarter`         | TEXT    | 否   | 否   |                               |
| `month`           | TEXT    | 否   | 否   |                               |
| `category`        | TEXT    | 否   | 否   |                               |
| `establishment`   | TEXT    | 否   | 否   |                               |
| `head_count`      | TEXT    | 否   | 否   |                               |
| `live_weight`     | TEXT    | 否   | 否   |                               |
| `weight_3rd`      | TEXT    | 否   | 否   |                               |
| `weight_4th`      | TEXT    | 否   | 否   |                               |
| `yield_3rd`       | TEXT    | 否   | 否   |                               |
| `yield_4th`       | TEXT    | 否   | 否   |                               |
| `datasource_info` | TEXT    | 否   | 否   | GIF - Gerencia de Información |
| `datasource`      | TEXT    | 否   | 否   | INAC_Uruguay                  |
| `dataset`         | TEXT    | 否   | 否   | inac                          |

#### `inac_weekly_dressing_grafico` (66 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 1                                                  |
| `row_label`  | TEXT    | 否   | 否   | EVOLUCION SEMANAL DE PESOS PROMEDIO, RENDIMIENTO Y |
| `value_1`    | TEXT    | 否   | 否   |                                                    |
| `value_2`    | TEXT    | 否   | 否   |                                                    |
| `value_3`    | TEXT    | 否   | 否   |                                                    |
| `value_4`    | TEXT    | 否   | 否   |                                                    |
| `value_5`    | TEXT    | 否   | 否   |                                                    |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay                                       |
| `dataset`    | TEXT    | 否   | 否   | inac                                               |

#### `inac_weekly_slaughter_bovinos` (1,126 行)

| 列名          | 类型    | 非空 | 主键 | 样本值                   |
| ------------- | ------- | ---- | ---- | ------------------------ |
| `id`          | INTEGER | 否   | 是   | 1                        |
| `start_date`  | TEXT    | 否   | 否   | FAENA SEMANAL DE BOVINOS |
| `end_date`    | TEXT    | 否   | 否   |                          |
| `novillos`    | TEXT    | 否   | 否   |                          |
| `vacas`       | TEXT    | 否   | 否   |                          |
| `vaquillonas` | TEXT    | 否   | 否   |                          |
| `terneros`    | TEXT    | 否   | 否   |                          |
| `toros`       | TEXT    | 否   | 否   |                          |
| `total`       | TEXT    | 否   | 否   |                          |
| `datasource`  | TEXT    | 否   | 否   | INAC_Uruguay             |
| `dataset`     | TEXT    | 否   | 否   | inac                     |

#### `inac_weekly_slaughter_ovinos` (1,126 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                  |
| ------------ | ------- | ---- | ---- | ----------------------- |
| `id`         | INTEGER | 否   | 是   | 1                       |
| `start_date` | TEXT    | 否   | 否   | FAENA SEMANAL DE OVINOS |
| `end_date`   | TEXT    | 否   | 否   |                         |
| `borregos`   | TEXT    | 否   | 否   |                         |
| `capones`    | TEXT    | 否   | 否   |                         |
| `carneros`   | TEXT    | 否   | 否   |                         |
| `corderos`   | TEXT    | 否   | 否   |                         |
| `ovejas`     | TEXT    | 否   | 否   |                         |
| `total`      | TEXT    | 否   | 否   |                         |
| `datasource` | TEXT    | 否   | 否   | INAC_Uruguay            |
| `dataset`    | TEXT    | 否   | 否   | inac                    |

</details>

### 📦 cattle_usa.db

- **数据源**: `usa`, `mars`, `ers_feed_grains`, `ers_livestock_outlook`, `nass_cattle_inventory`, `us_drought`, `cold_storage`, `cftc_cot`, `nass_pasture_crop`, `nass_pasture_condition`, `ams_lmr`, `fas_gats`
- **表数**: 59

| 表名 | 行数 | 列数 | 列名 |
| --- | --- | --- | --- |
| `_downloaded_files` | 10 | 6 | source_key, url, local_path, file_size, downloaded_at, status |
| `_fetch_state` | 7 | 7 | source_name, last_fetch_at, last_date, etag, last_modified, row_count, updated_at |
| `ams_lmr_boxed_beef` | 1,152 | 14 | id, report_date, report_slug, report_end_date, published_at, cutout_name, quality_grade, cut_type, price_type, price_dollars_per_cwt, load_count, change_prev_week, change_prev_year, inserted_at |
| `ams_lmr_cattle_prices` | 864 | 15 | id, report_date, report_slug, report_end_date, published_at, category, quality_grade, weight_range, trade_type, price_type, price_dollars_per_cwt, head_count, avg_weight_lbs, avg_dress_pct, inserted_at |
| `cftc_cot` | 58 | 19 | id, report_date, commodity_code, commodity_name, report_type, source_report, prod_merc_long, prod_merc_short, managed_money_long, managed_money_short, managed_money_spread, other_rept_long, other_rept_short, total_long, total_short, open_interest, change_oi, conc_gross_le4_long, conc_gross_se4_short |
| `ers_feed_grains` | 5,392 | 8 | id, commodity, metric, unit, year, value, source_url, fetched_at |
| `ers_livestock_outlook` | 259 | 10 | id, category, metric, unit, year, quarter, value, is_forecast, source_url, fetched_at |
| `exchange_rate` | 11 | 3 | year, rate, updated_at |
| `fas_gats_beef_trade` | 77 | 11 | id, date, reporter_code, partner_code, hs_code, hs_desc, flow, value_usd, quantity_kg, quantity_unit, inserted_at |
| `fetch_state` | 36 | 7 | source, dataset, slice_key, completed, row_count, updated_at, last_data_date |
| `mars_boxed_beef` | 949 | 17 | id, report_date, slug_id, slug_name, report_title, published_at, report_begin_date, report_end_date, cutout_name, cutout_type, price_type, price_dollars_per_cwt, load_count, change_prev_day, change_week_ago, change_year_ago, inserted_at |
| `mars_daily_summary` | 288 | 14 | id, report_date, slug_id, slug_name, report_title, published_at, report_begin_date, report_end_date, category, state, head_count, avg_price_dollars_per_cwt, avg_weight_lbs, inserted_at |
| `mars_direct_slaughter` | 288 | 16 | id, report_date, slug_id, slug_name, report_title, published_at, report_begin_date, report_end_date, category, price_type, price_dollars_per_cwt, head_count, avg_weight_lbs, change_prev_week, change_prev_year, inserted_at |
| `mars_feeder_cattle` | 1,585 | 17 | id, report_date, slug_id, slug_name, report_title, published_at, report_begin_date, report_end_date, state, weight_class, price_type, price_dollars_per_cwt, head_count, change_prev_week, change_week_ago, change_year_ago, inserted_at |
| `mars_feedlot_cost` | 629 | 15 | id, report_date, slug_id, slug_name, report_title, published_at, report_begin_date, report_end_date, cost_type, cost_category, cost_dollars_per_head, cost_dollars_per_cwt, change_prev_week, change_prev_year, inserted_at |
| `mars_weekly_slaughter` | 4,533 | 14 | id, report_date, slug_id, slug_name, report_title, published_at, report_begin_date, report_end_date, species, category, head_count, change_prev_week, change_prev_year, inserted_at |
| `nass_cattle_data` | 423,560 | 24 | id, crawled_at, row_hash, year, freq_desc, state_name, state_alpha, agg_level_desc, county_name, commodity_desc, class_desc, util_practice_desc, statisticcat_desc, prodn_practice_desc, unit_desc, short_desc, Value, sector_desc, group_desc, domain_desc, domaincat_desc, reference_period_desc, source_desc, location_desc |
| `nass_cattle_inventory` | 646 | 13 | id, year, period_type, period_desc, commodity_desc, short_desc, statisticcat_desc, unit_desc, value, state_name, state_alpha, reference_period_desc, inserted_at |
| `nass_cattle_on_feed` | 32 | 13 | id, year, period_type, period_desc, commodity_desc, short_desc, statisticcat_desc, unit_desc, value, state_name, state_alpha, reference_period_desc, inserted_at |
| `nass_cold_storage` | 4,956 | 13 | id, year, period_type, period_desc, commodity_desc, short_desc, statisticcat_desc, unit_desc, value, state_name, state_alpha, reference_period_desc, inserted_at |
| `nass_crop_progress` | 51,535 | 8 | id, commodity, state_code, state_name, year, week_ending, stage, value |
| `nass_pasture_condition` | 4,180 | 8 | state_code, state_name, week_ending, condition_class, condition_pct, year, data_type, inserted_at |
| `us_drought_monitor` | 8,322 | 10 | id, week_start, week_end, drought_level, area_pct, area_sqmi, total_area_pct, population_affected, source_url, fetched_at |
| `usda_cattle_all_inventory` | 15 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_calf_crop` | 34 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_cows` | 34 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_feeding` | 260 | 9 | commodity_desc, geography_desc, attribute_desc, unit_desc, timeperiod_desc, year_id, month_id, amount, row_hash |
| `usda_cattle_heifers` | 52 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_inshipments` | 52 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_inventory` | 263 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_marketings` | 19 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_operations` | 4 | 4 | table_id, row_type, value, row_hash |
| `usda_cattle_steers` | 34 | 4 | table_id, row_type, value, row_hash |
| `usda_dairy_annual` | 611 | 6 | year, category, data_item, value, units, row_hash |
| `usda_dairy_cows_state` | 13,888 | 8 | table, year, data_item, region, state, value, units, row_hash |
| `usda_dairy_milk_prod` | 705 | 9 | year, period, timeperiod_id, timeperiod_name, aggregation, data_item, value, units, row_hash |
| `usda_dairy_milk_supply` | 7,862 | 10 | product, year, period, timeperiod_id, frequency, category, data_item, quantity, units, row_hash |
| `usda_dairy_product_supply` | 13,937 | 11 | table, year, period, timeperiod_id, frequency, product, category, data_item, quantity, units, row_hash |
| `usda_dairy_situation` | 576 | 9 | year, period, timeperiod_id, frequency, category, data_item, value, unit, row_hash |
| `usda_feeder_supply` | 242 | 5 | attribute_desc, unit_desc, year_id, amount, row_hash |
| `usda_heifers_herd` | 345 | 7 | commodity_desc, table_name, attribute_desc, unit_desc, year_id, amount, row_hash |
| `usda_livestock_prices` | 4,460 | 9 | commodity_desc, geography_desc, attribute_desc, unit_desc, year_id, month_id, month_desc, amount, row_hash |
| `usda_livestock_slaughter` | 434 | 4 | table_id, row_type, value, row_hash |
| `usda_lmprs_prices` | 288 | 6 | id, report_type, report_begin_date, report_end_date, price_dollars_per_cwt, inserted_at |
| `usda_meat_stats` | 73,554 | 9 | commodity_desc, attribute_desc, table_name, unit_desc, year_id, timeperiod_id, timeperiod_desc, amount, row_hash |
| `usda_meat_supply` | 28,097 | 8 | commodity_desc, attribute_desc, unit_desc, year_id, timeperiod_id, timeperiod_desc, amount, row_hash |
| `usda_slaughter_avg_dressed_weight` | 46 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_avg_live_weight` | 46 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_calves_commercial` | 6 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_cattle_commercial` | 6 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_cattle_fi` | 12 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_hogs_fi` | 46 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_pct_change` | 12 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_red_meat_comm` | 12 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_red_meat_prod` | 46 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_red_meat_prod_state` | 21 | 4 | table_id, row_type, value, row_hash |
| `usda_slaughter_sheep_fi` | 46 | 4 | table_id, row_type, value, row_hash |
| `usda_weekly_meat_production` | 5 | 9 | id, crawled_at, week_ending, report_date, beef_million_lbs, pork_million_lbs, red_meat_total_million_lbs, raw_report, cattle_slaughter_head |
| `usda_wholesale_prices` | 7,013 | 9 | commodity_desc, geography_desc, attribute_desc, unit_desc, year_id, month_id, month_desc, amount, row_hash |

<details>
<summary>📋 字段详情（点击展开）</summary>

#### `_downloaded_files` (10 行)

| 列名            | 类型    | 非空 | 主键 | 样本值                                             |
| --------------- | ------- | ---- | ---- | -------------------------------------------------- |
| `source_key`    | TEXT    | 否   | 是   | lstk_202606.zip                                    |
| `url`           | TEXT    | 否   | 否   | https://usda.library.cornell.edu/sites/default/rel |
| `local_path`    | TEXT    | 否   | 否   | C:\Users\Scarcity\Desktop\Data-analysis\data\cattl |
| `file_size`     | INTEGER | 否   | 否   | 23767                                              |
| `downloaded_at` | TEXT    | 否   | 否   | 2026-07-24 13:53:55                                |
| `status`        | TEXT    | 否   | 否   | ok                                                 |

#### `_fetch_state` (7 行)

| 列名            | 类型    | 非空 | 主键 | 样本值              |
| --------------- | ------- | ---- | ---- | ------------------- |
| `source_name`   | TEXT    | 否   | 是   | 2026-07-27 12:53:37 |
| `last_fetch_at` | TEXT    | 是   | 否   | 2026-07-31 18:03:50 |
| `last_date`     | TEXT    | 否   | 否   | usa_adapter         |
| `etag`          | TEXT    | 否   | 否   | NULL                |
| `last_modified` | TEXT    | 否   | 否   | NULL                |
| `row_count`     | INTEGER | 否   | 否   | 0                   |
| `updated_at`    | TEXT    | 是   | 否   | 2026-07-31 18:03:50 |

#### `ams_lmr_boxed_beef` (1,152 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值              |
| ----------------------- | ------- | ---- | ---- | ------------------- |
| `id`                    | INTEGER | 否   | 是   | 1                   |
| `report_date`           | TEXT    | 是   | 否   | 2020-01-01          |
| `report_slug`           | TEXT    | 是   | 否   | LM_CT106            |
| `report_end_date`       | TEXT    | 否   | 否   | NULL                |
| `published_at`          | TEXT    | 否   | 否   | NULL                |
| `cutout_name`           | TEXT    | 是   | 否   | Chuck               |
| `quality_grade`         | TEXT    | 是   | 否   | Choice              |
| `cut_type`              | TEXT    | 是   | 否   | primal              |
| `price_type`            | TEXT    | 是   | 否   | cutout_value        |
| `price_dollars_per_cwt` | REAL    | 否   | 否   | 263.71              |
| `load_count`            | INTEGER | 否   | 否   | 280                 |
| `change_prev_week`      | REAL    | 否   | 否   | NULL                |
| `change_prev_year`      | REAL    | 否   | 否   | NULL                |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-07-22 16:09:43 |

#### `ams_lmr_cattle_prices` (864 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值              |
| ----------------------- | ------- | ---- | ---- | ------------------- |
| `id`                    | INTEGER | 否   | 是   | 1                   |
| `report_date`           | TEXT    | 是   | 否   | 2020-01-01          |
| `report_slug`           | TEXT    | 是   | 否   | LM_CT100            |
| `report_end_date`       | TEXT    | 否   | 否   | NULL                |
| `published_at`          | TEXT    | 否   | 否   | NULL                |
| `category`              | TEXT    | 是   | 否   | Steer               |
| `quality_grade`         | TEXT    | 是   | 否   |                     |
| `weight_range`          | TEXT    | 是   | 否   | 1400-1500           |
| `trade_type`            | TEXT    | 是   | 否   | negotiated          |
| `price_type`            | TEXT    | 是   | 否   | weighted_avg        |
| `price_dollars_per_cwt` | REAL    | 否   | 否   | 192.74              |
| `head_count`            | INTEGER | 否   | 否   | 3200                |
| `avg_weight_lbs`        | REAL    | 否   | 否   | 1450.0              |
| `avg_dress_pct`         | REAL    | 否   | 否   | 63.0                |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-07-22 16:09:43 |

#### `cftc_cot` (58 行)

| 列名                   | 类型    | 非空 | 主键 | 样本值        |
| ---------------------- | ------- | ---- | ---- | ------------- |
| `id`                   | INTEGER | 否   | 是   | 1             |
| `report_date`          | TEXT    | 是   | 否   | 2026-07-21    |
| `commodity_code`       | TEXT    | 是   | 否   | 057           |
| `commodity_name`       | TEXT    | 否   | 否   | Live Cattle   |
| `report_type`          | TEXT    | 是   | 否   | FutOnly       |
| `source_report`        | TEXT    | 是   | 否   | disaggregated |
| `prod_merc_long`       | REAL    | 否   | 否   | 37121.0       |
| `prod_merc_short`      | REAL    | 否   | 否   | 149142.0      |
| `managed_money_long`   | REAL    | 否   | 否   | 90219.0       |
| `managed_money_short`  | REAL    | 否   | 否   | 14538.0       |
| `managed_money_spread` | REAL    | 否   | 否   | 46414.0       |
| `other_rept_long`      | REAL    | 否   | 否   | 12936.0       |
| `other_rept_short`     | REAL    | 否   | 否   | 33603.0       |
| `total_long`           | REAL    | 否   | 否   | 274737.0      |
| `total_short`          | REAL    | 否   | 否   | 268648.0      |
| `open_interest`        | REAL    | 否   | 否   | 303089.0      |
| `change_oi`            | REAL    | 否   | 否   | -8677.0       |
| `conc_gross_le4_long`  | REAL    | 否   | 否   | 14.4          |
| `conc_gross_se4_short` | REAL    | 否   | 否   | 14.1          |

#### `ers_feed_grains` (5,392 行)

| 列名         | 类型    | 非空 | 主键 | 样本值                                             |
| ------------ | ------- | ---- | ---- | -------------------------------------------------- |
| `id`         | INTEGER | 否   | 是   | 722281                                             |
| `commodity`  | TEXT    | 是   | 否   | Barley                                             |
| `metric`     | TEXT    | 是   | 否   | Area harvested for grain                           |
| `unit`       | TEXT    | 是   | 否   | Million acres                                      |
| `year`       | INTEGER | 是   | 否   | 1866                                               |
| `value`      | REAL    | 否   | 否   | 0.754                                              |
| `source_url` | TEXT    | 是   | 否   | https://www.ers.usda.gov/media/5766/feed-grains-ye |
| `fetched_at` | TEXT    | 是   | 否   | 2026-07-24T13:52:30Z                               |

#### `ers_livestock_outlook` (259 行)

| 列名          | 类型    | 非空 | 主键 | 样本值                                             |
| ------------- | ------- | ---- | ---- | -------------------------------------------------- |
| `id`          | INTEGER | 否   | 是   | 598975                                             |
| `category`    | TEXT    | 是   | 否   | production                                         |
| `metric`      | TEXT    | 是   | 否   | month_id                                           |
| `unit`        | TEXT    | 是   | 否   | Million lbs                                        |
| `year`        | INTEGER | 是   | 否   | 2026                                               |
| `quarter`     | TEXT    | 否   | 否   |                                                    |
| `value`       | REAL    | 否   | 否   | 5.0                                                |
| `is_forecast` | INTEGER | 是   | 否   | 0                                                  |
| `source_url`  | TEXT    | 是   | 否   | https://www.ers.usda.gov/media/5539/livestock-dome |
| `fetched_at`  | TEXT    | 是   | 否   | 2026-07-24T13:53:04Z                               |

#### `exchange_rate` (11 行)

| 列名         | 类型    | 非空 | 主键 | 样本值              |
| ------------ | ------- | ---- | ---- | ------------------- |
| `year`       | INTEGER | 否   | 是   | 2016                |
| `rate`       | REAL    | 是   | 否   | 6.6425              |
| `updated_at` | TEXT    | 否   | 否   | 2026-07-31 16:32:47 |

#### `fas_gats_beef_trade` (77 行)

| 列名            | 类型    | 非空 | 主键 | 样本值                 |
| --------------- | ------- | ---- | ---- | ---------------------- |
| `id`            | INTEGER | 否   | 是   | 1                      |
| `date`          | TEXT    | 是   | 否   | 2024-01-01             |
| `reporter_code` | TEXT    | 是   | 否   | BR                     |
| `partner_code`  | TEXT    | 是   | 否   | CHN                    |
| `hs_code`       | TEXT    | 是   | 否   | 0202                   |
| `hs_desc`       | TEXT    | 是   | 否   | Beef Frozen (冷冻牛肉) |
| `flow`          | TEXT    | 是   | 否   | export                 |
| `value_usd`     | REAL    | 否   | 否   | 5979703282.0           |
| `quantity_kg`   | REAL    | 否   | 否   | 1322602263.0           |
| `quantity_unit` | TEXT    | 否   | 否   | KG                     |
| `inserted_at`   | TEXT    | 是   | 否   | 2026-07-31 11:33:43    |

#### `fetch_state` (36 行)

| 列名             | 类型    | 非空 | 主键 | 样本值              |
| ---------------- | ------- | ---- | ---- | ------------------- |
| `source`         | TEXT    | 否   | 是   | usa                 |
| `dataset`        | TEXT    | 否   | 是   | usda_meat_stats     |
| `slice_key`      | TEXT    | 否   | 是   | meat_stats          |
| `completed`      | INTEGER | 否   | 否   | 1                   |
| `row_count`      | INTEGER | 否   | 否   | 73554               |
| `updated_at`     | TEXT    | 否   | 否   | 2026-07-07 02:53:59 |
| `last_data_date` | TEXT    | 否   | 否   |                     |

#### `mars_boxed_beef` (949 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值               |
| ----------------------- | ------- | ---- | ---- | -------------------- |
| `id`                    | INTEGER | 否   | 是   | 3797                 |
| `report_date`           | TEXT    | 是   | 否   | 2000-01-01           |
| `slug_id`               | TEXT    | 是   | 否   | ers_wholesale        |
| `slug_name`             | TEXT    | 是   | 否   | ERS_Wholesale_Prices |
| `report_title`          | TEXT    | 否   | 否   | NULL                 |
| `published_at`          | TEXT    | 否   | 否   | NULL                 |
| `report_begin_date`     | TEXT    | 否   | 否   | NULL                 |
| `report_end_date`       | TEXT    | 否   | 否   | NULL                 |
| `cutout_name`           | TEXT    | 是   | 否   | Choice               |
| `cutout_type`           | TEXT    | 是   | 否   | 1-3 600-900 lbs      |
| `price_type`            | TEXT    | 是   | 否   | cutout_value         |
| `price_dollars_per_cwt` | REAL    | 否   | 否   | 114.74               |
| `load_count`            | INTEGER | 否   | 否   | 0                    |
| `change_prev_day`       | REAL    | 否   | 否   | NULL                 |
| `change_week_ago`       | REAL    | 否   | 否   | NULL                 |
| `change_year_ago`       | REAL    | 否   | 否   | NULL                 |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-07-24 13:52:00  |

#### `mars_daily_summary` (288 行)

| 列名                        | 类型    | 非空 | 主键 | 样本值              |
| --------------------------- | ------- | ---- | ---- | ------------------- |
| `id`                        | INTEGER | 否   | 是   | 2803                |
| `report_date`               | TEXT    | 是   | 否   | 2020-01-01          |
| `slug_id`                   | TEXT    | 是   | 否   | ams_2460            |
| `slug_name`                 | TEXT    | 是   | 否   |                     |
| `report_title`              | TEXT    | 否   | 否   |                     |
| `published_at`              | TEXT    | 否   | 否   |                     |
| `report_begin_date`         | TEXT    | 否   | 否   |                     |
| `report_end_date`           | TEXT    | 否   | 否   |                     |
| `category`                  | TEXT    | 是   | 否   | Bull                |
| `state`                     | TEXT    | 是   | 否   |                     |
| `head_count`                | INTEGER | 否   | 否   | 2823                |
| `avg_price_dollars_per_cwt` | REAL    | 否   | 否   | 110.64333333333333  |
| `avg_weight_lbs`            | REAL    | 否   | 否   | 1900.0              |
| `inserted_at`               | TEXT    | 是   | 否   | 2026-07-30 01:16:31 |

#### `mars_direct_slaughter` (288 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值              |
| ----------------------- | ------- | ---- | ---- | ------------------- |
| `id`                    | INTEGER | 否   | 是   | 6262                |
| `report_date`           | TEXT    | 是   | 否   | 2020-01-01          |
| `slug_id`               | TEXT    | 是   | 否   | ams_2495            |
| `slug_name`             | TEXT    | 是   | 否   |                     |
| `report_title`          | TEXT    | 否   | 否   |                     |
| `published_at`          | TEXT    | 否   | 否   |                     |
| `report_begin_date`     | TEXT    | 否   | 否   |                     |
| `report_end_date`       | TEXT    | 否   | 否   |                     |
| `category`              | TEXT    | 是   | 否   | Steer               |
| `price_type`            | TEXT    | 是   | 否   | negotiated          |
| `price_dollars_per_cwt` | REAL    | 否   | 否   | 192.74              |
| `head_count`            | INTEGER | 否   | 否   | 3200                |
| `avg_weight_lbs`        | REAL    | 否   | 否   | 1450.0              |
| `change_prev_week`      | REAL    | 否   | 否   | NULL                |
| `change_prev_year`      | REAL    | 否   | 否   | NULL                |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-07-30 01:16:31 |

#### `mars_feeder_cattle` (1,585 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值               |
| ----------------------- | ------- | ---- | ---- | -------------------- |
| `id`                    | INTEGER | 否   | 是   | 6341                 |
| `report_date`           | TEXT    | 是   | 否   | 2000-01-01           |
| `slug_id`               | TEXT    | 是   | 否   | ers_livestock        |
| `slug_name`             | TEXT    | 是   | 否   | ERS_Livestock_Prices |
| `report_title`          | TEXT    | 否   | 否   | NULL                 |
| `published_at`          | TEXT    | 否   | 否   | NULL                 |
| `report_begin_date`     | TEXT    | 否   | 否   | NULL                 |
| `report_end_date`       | TEXT    | 否   | 否   | NULL                 |
| `state`                 | TEXT    | 是   | 否   | OK                   |
| `weight_class`          | TEXT    | 是   | 否   | Steers 500-550 lbs   |
| `price_type`            | TEXT    | 是   | 否   | weighted_avg         |
| `price_dollars_per_cwt` | REAL    | 否   | 否   | 102.24               |
| `head_count`            | INTEGER | 否   | 否   | 0                    |
| `change_prev_week`      | REAL    | 否   | 否   | NULL                 |
| `change_week_ago`       | REAL    | 否   | 否   | NULL                 |
| `change_year_ago`       | REAL    | 否   | 否   | NULL                 |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-07-24 13:52:00  |

#### `mars_feedlot_cost` (629 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值                        |
| ----------------------- | ------- | ---- | ---- | ----------------------------- |
| `id`                    | INTEGER | 否   | 是   | 2517                          |
| `report_date`           | TEXT    | 是   | 否   | 2000-01-01                    |
| `slug_id`               | TEXT    | 是   | 否   | ers_livestock                 |
| `slug_name`             | TEXT    | 是   | 否   | ERS_Livestock_Prices          |
| `report_title`          | TEXT    | 否   | 否   | NULL                          |
| `published_at`          | TEXT    | 否   | 否   | NULL                          |
| `report_begin_date`     | TEXT    | 否   | 否   | NULL                          |
| `report_end_date`       | TEXT    | 否   | 否   | NULL                          |
| `cost_type`             | TEXT    | 是   | 否   | TX/OK/NM Steers 35-65% Choice |
| `cost_category`         | TEXT    | 是   | 否   | Live Cattle Input             |
| `cost_dollars_per_head` | REAL    | 否   | 否   | NULL                          |
| `cost_dollars_per_cwt`  | REAL    | 否   | 否   | 69.07                         |
| `change_prev_week`      | REAL    | 否   | 否   | NULL                          |
| `change_prev_year`      | REAL    | 否   | 否   | NULL                          |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-07-24 13:52:00           |

#### `mars_weekly_slaughter` (4,533 行)

| 列名                | 类型    | 非空 | 主键 | 样本值              |
| ------------------- | ------- | ---- | ---- | ------------------- |
| `id`                | INTEGER | 否   | 是   | 18173               |
| `report_date`       | TEXT    | 是   | 否   | 2026-05-01          |
| `slug_id`           | TEXT    | 是   | 否   | ers_meat_stats      |
| `slug_name`         | TEXT    | 是   | 否   | ERS_Meat_Statistics |
| `report_title`      | TEXT    | 否   | 否   | NULL                |
| `published_at`      | TEXT    | 否   | 否   | NULL                |
| `report_begin_date` | TEXT    | 否   | 否   | NULL                |
| `report_end_date`   | TEXT    | 否   | 否   | NULL                |
| `species`           | TEXT    | 是   | 否   | Cattle              |
| `category`          | TEXT    | 是   | 否   | Cattle Total        |
| `head_count`        | INTEGER | 否   | 否   | 11411000            |
| `change_prev_week`  | REAL    | 否   | 否   | NULL                |
| `change_prev_year`  | REAL    | 否   | 否   | NULL                |
| `inserted_at`       | TEXT    | 是   | 否   | 2026-07-24 13:52:01 |

#### `nass_cattle_data` (423,560 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 是 | 1 |
| `crawled_at` | TEXT | 否 | 否 | 2026-07-04T14:37:18.085637 |
| `row_hash` | TEXT | 否 | 否 | daf76d1d42e621a5 |
| `year` | TEXT | 否 | 否 | 2025 |
| `freq_desc` | TEXT | 否 | 否 | ANNUAL |
| `state_name` | TEXT | 否 | 否 | US TOTAL |
| `state_alpha` | TEXT | 否 | 否 | US |
| `agg_level_desc` | TEXT | 否 | 否 | NATIONAL |
| `county_name` | TEXT | 否 | 否 |  |
| `commodity_desc` | TEXT | 否 | 否 | CATTLE |
| `class_desc` | TEXT | 否 | 否 | BULLS |
| `util_practice_desc` | TEXT | 否 | 否 | SLAUGHTER, COMMERCIAL, FI |
| `statisticcat_desc` | TEXT | 否 | 否 | SLAUGHTERED |
| `prodn_practice_desc` | TEXT | 否 | 否 | ALL PRODUCTION PRACTICES |
| `unit_desc` | TEXT | 否 | 否 | HEAD |
| `short_desc` | TEXT | 否 | 否 | CATTLE, BULLS, SLAUGHTER, COMMERCIAL, FI - SLAUGHT |
| `Value` | TEXT | 否 | 否 | 446,600 |
| `sector_desc` | TEXT | 否 | 否 | ANIMALS & PRODUCTS |
| `group_desc` | TEXT | 否 | 否 | LIVESTOCK |
| `domain_desc` | TEXT | 否 | 否 | TOTAL |
| `domaincat_desc` | TEXT | 否 | 否 | NOT SPECIFIED |
| `reference_period_desc` | TEXT | 否 | 否 | YEAR |
| `source_desc` | TEXT | 否 | 否 | SURVEY |
| `location_desc` | TEXT | 否 | 否 | US TOTAL |

#### `nass_cattle_inventory` (646 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 是 | 1 |
| `year` | INTEGER | 是 | 否 | 2022 |
| `period_type` | TEXT | 是 | 否 | ANNUAL |
| `period_desc` | TEXT | 是 | 否 | YEAR |
| `commodity_desc` | TEXT | 是 | 否 | CATTLE |
| `short_desc` | TEXT | 是 | 否 | CATTLE, PRODUCTION CONTRACT, ON FEED - PRODUCTION, |
| `statisticcat_desc` | TEXT | 是 | 否 | PRODUCTION |
| `unit_desc` | TEXT | 是 | 否 | HEAD |
| `value` | REAL | 否 | 否 | NULL |
| `state_name` | TEXT | 是 | 否 | US TOTAL |
| `state_alpha` | TEXT | 是 | 否 | US |
| `reference_period_desc` | TEXT | 是 | 否 | YEAR |
| `inserted_at` | TEXT | 是 | 否 | 2026-07-15 17:05:44 |

#### `nass_cattle_on_feed` (32 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值                      |
| ----------------------- | ------- | ---- | ---- | --------------------------- |
| `id`                    | INTEGER | 否   | 是   | 1                           |
| `year`                  | INTEGER | 是   | 否   | 2022                        |
| `period_type`           | TEXT    | 是   | 否   | ANNUAL                      |
| `period_desc`           | TEXT    | 是   | 否   | YEAR                        |
| `commodity_desc`        | TEXT    | 是   | 否   | CATTLE                      |
| `short_desc`            | TEXT    | 是   | 否   | CATTLE, ON FEED - INVENTORY |
| `statisticcat_desc`     | TEXT    | 是   | 否   | INVENTORY                   |
| `unit_desc`             | TEXT    | 是   | 否   | HEAD                        |
| `value`                 | REAL    | 否   | 否   | NULL                        |
| `state_name`            | TEXT    | 是   | 否   | US TOTAL                    |
| `state_alpha`           | TEXT    | 是   | 否   | US                          |
| `reference_period_desc` | TEXT    | 是   | 否   | END OF DEC                  |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-07-24 05:28:08         |

#### `nass_cold_storage` (4,956 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 是 | 4953 |
| `year` | INTEGER | 是 | 否 | 2026 |
| `period_type` | TEXT | 是 | 否 | POINT IN TIME |
| `period_desc` | TEXT | 是 | 否 | END OF JAN |
| `commodity_desc` | TEXT | 是 | 否 | BEEF |
| `short_desc` | TEXT | 是 | 否 | BEEF, COLD STORAGE, FROZEN - STOCKS, MEASURED IN L |
| `statisticcat_desc` | TEXT | 是 | 否 | STOCKS |
| `unit_desc` | TEXT | 是 | 否 | LB |
| `value` | REAL | 否 | 否 | 427337000.0 |
| `state_name` | TEXT | 是 | 否 | US TOTAL |
| `state_alpha` | TEXT | 是 | 否 | US |
| `reference_period_desc` | TEXT | 是 | 否 | END OF JAN |
| `inserted_at` | TEXT | 是 | 否 | 2026-07-15 20:26:12 |

#### `nass_crop_progress` (51,535 行)

| 列名          | 类型    | 非空 | 主键 | 样本值     |
| ------------- | ------- | ---- | ---- | ---------- |
| `id`          | INTEGER | 否   | 是   | 1          |
| `commodity`   | TEXT    | 是   | 否   | CORN       |
| `state_code`  | TEXT    | 是   | 否   | US         |
| `state_name`  | TEXT    | 否   | 否   |            |
| `year`        | INTEGER | 是   | 否   | 2016       |
| `week_ending` | TEXT    | 否   | 否   | 2016-08-07 |
| `stage`       | TEXT    | 是   | 否   | DENTED     |
| `value`       | REAL    | 否   | 否   | 9.0        |

#### `nass_pasture_condition` (4,180 行)

| 列名              | 类型    | 非空 | 主键 | 样本值              |
| ----------------- | ------- | ---- | ---- | ------------------- |
| `state_code`      | TEXT    | 否   | 否   | US                  |
| `state_name`      | TEXT    | 否   | 否   |                     |
| `week_ending`     | TEXT    | 否   | 否   | 2026-05-03          |
| `condition_class` | TEXT    | 否   | 否   | PCT EXCELLENT       |
| `condition_pct`   | REAL    | 否   | 否   | 4.0                 |
| `year`            | INTEGER | 否   | 否   | 2026                |
| `data_type`       | TEXT    | 否   | 否   | EXCELLENT           |
| `inserted_at`     | TEXT    | 否   | 否   | 2026-07-31 18:50:24 |

#### `us_drought_monitor` (8,322 行)

| 列名 | 类型 | 非空 | 主键 | 样本值 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 是 | 241147 |
| `week_start` | TEXT | 是 | 否 | 2026-07-21 |
| `week_end` | TEXT | 是 | 否 | 2026-07-27 |
| `drought_level` | TEXT | 是 | 否 | None |
| `area_pct` | REAL | 是 | 否 | 44.96 |
| `area_sqmi` | REAL | 否 | 否 | 0.0 |
| `total_area_pct` | REAL | 否 | 否 | 0.0 |
| `population_affected` | INTEGER | 否 | 否 | 0 |
| `source_url` | TEXT | 是 | 否 | https://usdmdataservices.unl.edu/api/USStatistics/ |
| `fetched_at` | TEXT | 是 | 否 | 2026-07-24T13:52:36Z |

#### `usda_cattle_all_inventory` (15 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 31                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | All cattle and calves            |
| `row_hash` | TEXT | 否   | 否   | 132841e6cde0d0dc284acd1761f294e3 |

#### `usda_cattle_calf_crop` (34 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 35                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | de0f72d175a72b515d0a036548b3e4c0 |

#### `usda_cattle_cows` (34 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 34                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | 83a3ac72fd91463557c6639affc556f8 |

#### `usda_cattle_feeding` (260 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                           |
| ----------------- | ---- | ---- | ---- | -------------------------------- |
| `commodity_desc`  | TEXT | 否   | 否   | Cattle                           |
| `geography_desc`  | TEXT | 否   | 否   | High Plains                      |
| `attribute_desc`  | TEXT | 否   | 否   | Expenses: 750 pound feeder steer |
| `unit_desc`       | TEXT | 否   | 否   | dollars per head                 |
| `timeperiod_desc` | TEXT | 否   | 否   | Feb-25 to Jun-25                 |
| `year_id`         | TEXT | 否   | 否   | 2025                             |
| `month_id`        | TEXT | 否   | 否   | 2                                |
| `amount`          | TEXT | 否   | 否   | 2040.5250000000001               |
| `row_hash`        | TEXT | 否   | 是   | d56839465add551fe147fa40d779b42a |

#### `usda_cattle_heifers` (52 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 32                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | b3ad79c499855750dd9850ba78f2751f |

#### `usda_cattle_inshipments` (52 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 36                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | 24f250d396b8fcc6d2c24dffc9b0fbdc |

#### `usda_cattle_inventory` (263 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 31                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | All cattle and calves            |
| `row_hash` | TEXT | 否   | 否   | 132841e6cde0d0dc284acd1761f294e3 |

#### `usda_cattle_marketings` (19 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 37                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Arizona                          |
| `row_hash` | TEXT | 否   | 否   | e86443f0474233ce2b39a747da45dae8 |

#### `usda_cattle_operations` (4 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 20                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | All cattle and calves            |
| `row_hash` | TEXT | 否   | 否   | b3258aeecfd3bb2ed5651bc783064ada |

#### `usda_cattle_steers` (34 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 33                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | d238e22d53f433c19bfb8eb7a5971537 |

#### `usda_dairy_annual` (611 行)

| 列名        | 类型 | 非空 | 主键 | 样本值                                 |
| ----------- | ---- | ---- | ---- | -------------------------------------- |
| `year`      | TEXT | 否   | 否   | 1980                                   |
| `category`  | TEXT | 否   | 否   | January 1 inventory                    |
| `data_item` | TEXT | 否   | 否   | Milk cows and heifers that have calved |
| `value`     | TEXT | 否   | 否   | 10758.2                                |
| `units`     | TEXT | 否   | 否   | Thousand head                          |
| `row_hash`  | TEXT | 否   | 是   | b5b398955a43f5dbbf9cf334f1b73bdc       |

#### `usda_dairy_cows_state` (13,888 行)

| 列名        | 类型 | 非空 | 主键 | 样本值                           |
| ----------- | ---- | ---- | ---- | -------------------------------- |
| `table`     | TEXT | 否   | 否   | Milk cows                        |
| `year`      | TEXT | 否   | 否   | 1970                             |
| `data_item` | TEXT | 否   | 否   | Milk cows, average inventory     |
| `region`    | TEXT | 否   | 否   | Northeast                        |
| `state`     | TEXT | 否   | 否   | Connecticut                      |
| `value`     | TEXT | 否   | 否   | 59                               |
| `units`     | TEXT | 否   | 否   | Thousand head                    |
| `row_hash`  | TEXT | 否   | 是   | 376eadfc7da65581ff9aa36f566c3a67 |

#### `usda_dairy_milk_prod` (705 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                           |
| ----------------- | ---- | ---- | ---- | -------------------------------- |
| `year`            | TEXT | 否   | 否   | 1998                             |
| `period`          | TEXT | 否   | 否   | JAN-MAR                          |
| `timeperiod_id`   | TEXT | 否   | 否   | 13                               |
| `timeperiod_name` | TEXT | 否   | 否   | Quarter 1                        |
| `aggregation`     | TEXT | 否   | 否   | Not applicable                   |
| `data_item`       | TEXT | 否   | 否   | 16-percent protein feed value    |
| `value`           | TEXT | 否   | 否   | 5.31                             |
| `units`           | TEXT | 否   | 否   | Dollars per hundredweight        |
| `row_hash`        | TEXT | 否   | 是   | 23af09f1d411df1d2dc69e5efc6c352f |

#### `usda_dairy_milk_supply` (7,862 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `product`       | TEXT | 否   | 否   | M.E. Milk-fat basis, monthly     |
| `year`          | TEXT | 否   | 否   | 2011                             |
| `period`        | TEXT | 否   | 否   | January                          |
| `timeperiod_id` | TEXT | 否   | 否   | 1                                |
| `frequency`     | TEXT | 否   | 否   | Monthly                          |
| `category`      | TEXT | 否   | 否   | Supply                           |
| `data_item`     | TEXT | 否   | 否   | Beginning stocks                 |
| `quantity`      | TEXT | 否   | 否   | 10053.02                         |
| `units`         | TEXT | 否   | 否   | Million pounds                   |
| `row_hash`      | TEXT | 否   | 是   | b725c0359eca177e667fd5a98aa9341e |

#### `usda_dairy_product_supply` (13,937 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `table`         | TEXT | 否   | 否   | Amer cheese, monthly             |
| `year`          | TEXT | 否   | 否   | 2011                             |
| `period`        | TEXT | 否   | 否   | January                          |
| `timeperiod_id` | TEXT | 否   | 否   | 1                                |
| `frequency`     | TEXT | 否   | 否   | Monthly                          |
| `product`       | TEXT | 否   | 否   | American Style Cheese            |
| `category`      | TEXT | 否   | 否   | Supply                           |
| `data_item`     | TEXT | 否   | 否   | Beginning cold-storage stocks    |
| `quantity`      | TEXT | 否   | 否   | 630.789                          |
| `units`         | TEXT | 否   | 否   | Million pounds                   |
| `row_hash`      | TEXT | 否   | 是   | c4a5e616a965fc93c2555659bd0d7317 |

#### `usda_dairy_situation` (576 行)

| 列名            | 类型 | 非空 | 主键 | 样本值                           |
| --------------- | ---- | ---- | ---- | -------------------------------- |
| `year`          | TEXT | 否   | 否   | 2024                             |
| `period`        | TEXT | 否   | 否   | Annual                           |
| `timeperiod_id` | TEXT | 否   | 否   | 17                               |
| `frequency`     | TEXT | 否   | 否   | Annual                           |
| `category`      | TEXT | 否   | 否   | Consumer Price Indexes           |
| `data_item`     | TEXT | 否   | 否   | All food                         |
| `value`         | TEXT | 否   | 否   | 2.26                             |
| `unit`          | TEXT | 否   | 否   | Year-over-year percent change    |
| `row_hash`      | TEXT | 否   | 是   | d355ab6d5d664ed29e9b69badf2dcb96 |

#### `usda_feeder_supply` (242 行)

| 列名             | 类型 | 非空 | 主键 | 样本值                               |
| ---------------- | ---- | ---- | ---- | ------------------------------------ |
| `attribute_desc` | TEXT | 否   | 否   | On farms Jan 1: Calves under 500 lbs |
| `unit_desc`      | TEXT | 否   | 否   | 1,000 head                           |
| `year_id`        | TEXT | 否   | 否   | 2017                                 |
| `amount`         | TEXT | 否   | 否   | 14356.3                              |
| `row_hash`       | TEXT | 否   | 是   | 194b5420c399bbd53f9b214dd8cbabda     |

#### `usda_heifers_herd` (345 行)

| 列名             | 类型 | 非空 | 主键 | 样本值                           |
| ---------------- | ---- | ---- | ---- | -------------------------------- |
| `commodity_desc` | TEXT | 否   | 否   | Cattle                           |
| `table_name`     | TEXT | 否   | 否   | Total heifers entering cow herd  |
| `attribute_desc` | TEXT | 否   | 否   | Jan 1 cow inventory              |
| `unit_desc`      | TEXT | 否   | 否   | 1,000 head                       |
| `year_id`        | TEXT | 否   | 否   | 2017                             |
| `amount`         | TEXT | 否   | 否   | 40539.2                          |
| `row_hash`       | TEXT | 否   | 是   | b2429babd1c335254d226855547d4f72 |

#### `usda_livestock_prices` (4,460 行)

| 列名             | 类型 | 非空 | 主键 | 样本值                           |
| ---------------- | ---- | ---- | ---- | -------------------------------- |
| `commodity_desc` | TEXT | 否   | 否   | Cattle                           |
| `geography_desc` | TEXT | 否   | 否   | Texas/Oklahoma/New Mexico        |
| `attribute_desc` | TEXT | 否   | 否   | Steers 35-65 percent Choice      |
| `unit_desc`      | TEXT | 否   | 否   | Dollars per hundredweight        |
| `year_id`        | TEXT | 否   | 否   | 2026                             |
| `month_id`       | TEXT | 否   | 否   | 6                                |
| `month_desc`     | TEXT | 否   | 否   | June                             |
| `amount`         | TEXT | 否   | 否   | 256.5                            |
| `row_hash`       | TEXT | 否   | 是   | fb940372474bd1a4e6035542f1d3bfc8 |

#### `usda_livestock_slaughter` (434 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                                         |
| ---------- | ---- | ---- | ---- | ---------------------------------------------- |
| `table_id` | TEXT | 否   | 否   | 1                                              |
| `row_type` | TEXT | 否   | 否   | t                                              |
| `value`    | TEXT | 否   | 否   | Commercial Red Meat Production — United States |
| `row_hash` | TEXT | 否   | 否   | 6aa7498cdfe6e42ddaea1dbbfacff672               |

#### `usda_lmprs_prices` (288 行)

| 列名                    | 类型    | 非空 | 主键 | 样本值                     |
| ----------------------- | ------- | ---- | ---- | -------------------------- |
| `id`                    | INTEGER | 否   | 是   | 2                          |
| `report_type`           | TEXT    | 是   | 否   | Steer 1400-1500 negotiated |
| `report_begin_date`     | TEXT    | 是   | 否   | 2020-01-01                 |
| `report_end_date`       | TEXT    | 否   | 否   | NULL                       |
| `price_dollars_per_cwt` | REAL    | 否   | 否   | 168.29                     |
| `inserted_at`           | TEXT    | 是   | 否   | 2026-08-01 03:23:01        |

#### `usda_meat_stats` (73,554 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                                             |
| ----------------- | ---- | ---- | ---- | -------------------------------------------------- |
| `commodity_desc`  | TEXT | 否   | 否   | Beef                                               |
| `attribute_desc`  | TEXT | 否   | 否   | Cold storage                                       |
| `table_name`      | TEXT | 否   | 否   | Red meat and poultry beginning cold storage stocks |
| `unit_desc`       | TEXT | 否   | 否   | million pounds                                     |
| `year_id`         | TEXT | 否   | 否   | 1917                                               |
| `timeperiod_id`   | TEXT | 否   | 否   | 2                                                  |
| `timeperiod_desc` | TEXT | 否   | 否   | Feb-1917                                           |
| `amount`          | TEXT | 否   | 否   | 190.909                                            |
| `row_hash`        | TEXT | 否   | 是   | 2cf46aad5a9027925ec434d3fd7c7942                   |

#### `usda_meat_supply` (28,097 行)

| 列名              | 类型 | 非空 | 主键 | 样本值                           |
| ----------------- | ---- | ---- | ---- | -------------------------------- |
| `commodity_desc`  | TEXT | 否   | 否   | Beef                             |
| `attribute_desc`  | TEXT | 否   | 否   | Commercial Production            |
| `unit_desc`       | TEXT | 否   | 否   | Million pounds                   |
| `year_id`         | TEXT | 否   | 否   | 1989                             |
| `timeperiod_id`   | TEXT | 否   | 否   | 13                               |
| `timeperiod_desc` | TEXT | 否   | 否   | Q1 Jan-Mar                       |
| `amount`          | TEXT | 否   | 否   | 5530                             |
| `row_hash`        | TEXT | 否   | 是   | c934e81006d8d2af62b730ce85eab711 |

#### `usda_slaughter_avg_dressed_weight` (46 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 7                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | 1aa2ef39c0c1fd19593e37d2f0dfac24 |

#### `usda_slaughter_avg_live_weight` (46 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 6                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | f937999399d5d275a551ed4f2475e16c |

#### `usda_slaughter_calves_commercial` (6 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 2                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Beef                             |
| `row_hash` | TEXT | 否   | 否   | 3adc3d04eee78524d6ca27080110519a |

#### `usda_slaughter_cattle_commercial` (6 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 1                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Beef                             |
| `row_hash` | TEXT | 否   | 否   | b1815b153c06aadbccf30def4582fba5 |

#### `usda_slaughter_cattle_fi` (12 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 3                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Cattle                           |
| `row_hash` | TEXT | 否   | 否   | b3dfa7e49099f3fe946bb59716c57cb7 |

#### `usda_slaughter_hogs_fi` (46 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 4                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | a642549cf6a44aad6c626032393f5725 |

#### `usda_slaughter_pct_change` (12 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 11                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | 1                                |
| `row_hash` | TEXT | 否   | 否   | 54b4a46d94aa565da02a64565b881b33 |

#### `usda_slaughter_red_meat_comm` (12 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 10                               |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | 1                                |
| `row_hash` | TEXT | 否   | 否   | 4672710331750d76c85e018e7df8506e |

#### `usda_slaughter_red_meat_prod` (46 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 8                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | c5c84344899939f5254666ca91d1335c |

#### `usda_slaughter_red_meat_prod_state` (21 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 9                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Cattle                           |
| `row_hash` | TEXT | 否   | 否   | 817d6647c1d953f5cfbf3752c1076abb |

#### `usda_slaughter_sheep_fi` (46 行)

| 列名       | 类型 | 非空 | 主键 | 样本值                           |
| ---------- | ---- | ---- | ---- | -------------------------------- |
| `table_id` | TEXT | 否   | 否   | 5                                |
| `row_type` | TEXT | 否   | 否   | d                                |
| `value`    | TEXT | 否   | 否   | Alabama                          |
| `row_hash` | TEXT | 否   | 否   | 58a42c62a3a4101b8ab3cc929971e15b |

#### `usda_weekly_meat_production` (5 行)

| 列名                         | 类型    | 非空 | 主键 | 样本值                     |
| ---------------------------- | ------- | ---- | ---- | -------------------------- |
| `id`                         | INTEGER | 否   | 是   | 6                          |
| `crawled_at`                 | TEXT    | 否   | 否   | 2026-08-01T01:09:11.026384 |
| `week_ending`                | TEXT    | 否   | 否   | 18-Jul-26                  |
| `report_date`                | TEXT    | 否   | 否   | Jul 24, 2026               |
| `beef_million_lbs`           | REAL    | 否   | 否   | 464.5                      |
| `pork_million_lbs`           | REAL    | 否   | 否   | 493.7                      |
| `red_meat_total_million_lbs` | REAL    | 否   | 否   | 961.4                      |
| `raw_report`                 | TEXT    | 否   | 否   | NULL                       |
| `cattle_slaughter_head`      | INTEGER | 否   | 否   | 525000                     |

#### `usda_wholesale_prices` (7,013 行)

| 列名             | 类型 | 非空 | 主键 | 样本值                                         |
| ---------------- | ---- | ---- | ---- | ---------------------------------------------- |
| `commodity_desc` | TEXT | 否   | 否   | Beef                                           |
| `geography_desc` | TEXT | 否   | 否   | Central U.S.                                   |
| `attribute_desc` | TEXT | 否   | 否   | Boxed beef cutout Choice 1-3, 600 - 900 pounds |
| `unit_desc`      | TEXT | 否   | 否   | Dollars per hundredweight                      |
| `year_id`        | TEXT | 否   | 否   | 2026                                           |
| `month_id`       | TEXT | 否   | 否   | 6                                              |
| `month_desc`     | TEXT | 否   | 否   | June                                           |
| `amount`         | TEXT | 否   | 否   | 394.5                                          |
| `row_hash`       | TEXT | 否   | 是   | 350a52cfb92f63de1ec62eb589522183               |

</details>
