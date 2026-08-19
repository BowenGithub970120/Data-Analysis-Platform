# Cattle Global DB Schema

> 最后更新: 2026-07-25引擎: SQLite 3

## 概述

Cattle Global 是全球牛肉产业链数据模块，使用多库架构存储各产区数据。主库 `cattle_global.db` 存放汇总数据，各国/主题使用独立数据库。

## 数据库清单

| 数据库 | 路径 | 说明 | 表数 |
| --- | --- | --- | --- |
| cattle_global.db | `data/cattle_global/cattle_global.db` | 主库（汇总数据） | - |
| cattle_brazil.db | `data/cattle_global/cattle_brazil.db` | 巴西产区数据 | 16 |
| cattle_usa.db | `data/cattle_global/cattle_usa.db` | 美国产区数据 | 47 |
| cattle_climate.db | `data/cattle_global/cattle_climate.db` | 气候/遥感数据 | 39 |
| cattle_fao.db | `data/cattle_global/cattle_fao.db` | FAO 国际供需数据 | 7 |
| cattle_argentina.db | `data/cattle_global/cattle_argentina.db` | 阿根廷产区数据 | 28 |
| cattle_australia.db | `data/cattle_global/cattle_australia.db` | 澳大利亚产区数据 | 待盘点 |
| cattle_canada.db | `data/cattle_global/cattle_canada.db` | 加拿大产区数据 | 待盘点 |
| cattle_comtrade.db | `data/cattle_global/cattle_comtrade.db` | UN Comtrade 贸易数据 | 待盘点 |
| cattle_europe.db | `data/cattle_global/cattle_europe.db` | 欧洲产区数据 | 待盘点 |
| cattle_india.db | `data/cattle_global/cattle_india.db` | 印度产区数据 | 待盘点 |
| cattle_japan.db | `data/cattle_global/cattle_japan.db` | 日本产区数据 | 待盘点 |
| cattle_korea.db | `data/cattle_global/cattle_korea.db` | 韩国产区数据 | 待盘点 |
| cattle_mexico.db | `data/cattle_global/cattle_mexico.db` | 墨西哥产区数据 | 待盘点 |
| cattle_mla.db | `data/cattle_global/cattle_mla.db` | 澳大利亚 MLA 数据 | 待盘点 |
| cattle_new_zealand.db | `data/cattle_global/cattle_new_zealand.db` | 新西兰产区数据 | 待盘点 |
| cattle_uk.db | `data/cattle_global/cattle_uk.db` | 英国产区数据 | 待盘点 |
| cattle_uruguay.db | `data/cattle_global/cattle_uruguay.db` | 乌拉圭产区数据 | 待盘点 |

---

## 巴西 (cattle_brazil.db)

**路径**: `data/cattle_global/cattle_brazil.db` **表数**: 16

| 表名                     | 说明                     | 行数    |
| ------------------------ | ------------------------ | ------- |
| `secex_trade`            | SECEX 月度进出口贸易明细 | 183,665 |
| `cepea_precos`           | CEPEA 活牛日价格         | 35,500  |
| `b3_bgi_futures`         | B3 活牛期货合约          | 11,453  |
| `ibge_slaughter_state`   | IBGE 分州屠宰数据        | 17,466  |
| `ibge_slaughter_monthly` | IBGE 月度屠宰汇总        | 702     |
| `ipea_abate12_abpebo12`  | IPEA 屠宰-牛价(BO)       | 615     |
| `ipea_abate12_abpebv12`  | IPEA 屠宰-牛价(BV)       | 615     |
| `ipea_abate12_abpeno12`  | IPEA 屠宰-牛价(NO)       | 351     |
| `ipea_abate12_abpeva12`  | IPEA 屠宰-牛价(VA)       | 615     |
| `ipea_abate12_abqubo12`  | IPEA 屠宰-数量(BO)       | 615     |
| `ipea_abate12_abqubv12`  | IPEA 屠宰-数量(BV)       | 615     |
| `ipea_abate12_abquno12`  | IPEA 屠宰-数量(NO)       | 351     |
| `ipea_abate12_abquva12`  | IPEA 屠宰-数量(VA)       | 615     |
| `ipea_deral12_prbgo12`   | IPEA Deral 数据          | 437     |
| `ipea_ifs12_beefb12`     | IPEA IFS 牛肉价格        | 833     |
| `fetch_state`            | 采集状态记录             | 2,428   |

---

## 阿根廷 (cattle_argentina.db)

**路径**: `data/cattle_global/cattle_argentina.db` **表数**: 28 | **总行数**: ~420K | **最后补齐**: 2026-07-25

### MAG 表（11 张）

| 表名                        | 说明                   | 行数    |
| --------------------------- | ---------------------- | ------- |
| `mag_analitico_precios`     | MAG 价格分析（最大表） | 346,000 |
| `mag_precios_ruca`          | MAG RUCA 价格          | 24,000  |
| `mag_precios_categoria`     | MAG 分类价格           | 21,000  |
| `mag_entrada_provincia`     | MAG 分省入栏           | 9,500   |
| `mag_movimientos`           | MAG 牲畜流动           | 4,000   |
| `mag_arrendamientos`        | MAG 租赁数据           | 部分    |
| `mag_igmag`                 | MAG IGMAG 指数         | 部分    |
| `mag_totales_cabezas`       | MAG 总头数             | 部分    |
| `mag_entrada_consignatario` | MAG 委托入栏           | 部分    |
| `mag_novillitos_401`        | MAG 小公牛 401         | 部分    |
| `mag_fetch_state`           | MAG 采集状态           | -       |

### MAGYP 表（6 张）

MAGYP（Ministerio de Agricultura, Ganadería y Pesca）农业渔业部官方统计数据。

### IPCVA 表（6 张）

IPCVA（Instituto de Promoción de la Carne Vacuna Argentina）阿根廷牛肉推广研究所数据。

---

## 美国 (cattle_usa.db)

**路径**: `data/cattle_global/cattle_usa.db` **表数**: 47

### USDA 牛群/屠宰数据

| 表名                     | 说明                        | 行数    |
| ------------------------ | --------------------------- | ------- |
| `nass_cattle_data`       | NASS 牛群综合数据（最大表） | 423,560 |
| `nass_cattle_inventory`  | NASS 牛群存栏               | 646     |
| `nass_cattle_on_feed`    | NASS 育肥牛存栏             | 32      |
| `nass_cold_storage`      | NASS 冷库库存               | 4,952   |
| `nass_crop_progress`     | NASS 作物进度               | 51,372  |
| `nass_pasture_condition` | NASS 牧场状况               | 3,935   |

### USDA 详细屠宰指标

| 表名                        | 说明         | 行数 |
| --------------------------- | ------------ | ---- |
| `usda_cattle_inventory`     | 牛群存栏统计 | 263  |
| `usda_cattle_all_inventory` | 全品种存栏   | 15   |
| `usda_cattle_cows`          | 母牛存栏     | 34   |
| `usda_cattle_heifers`       | 育成母牛     | 52   |
| `usda_cattle_steers`        | 阉牛         | 34   |
| `usda_cattle_calf_crop`     | 犊牛产量     | 34   |
| `usda_cattle_feeding`       | 育肥数据     | 260  |
| `usda_cattle_inshipments`   | 入栏数据     | 52   |
| `usda_cattle_marketings`    | 出栏数据     | 19   |
| `usda_cattle_operations`    | 经营规模     | 4    |
| `usda_feeder_supply`        | 架子牛供给   | 242  |
| `usda_heifers_herd`         | 后备母牛群   | 345  |

### USDA 屠宰/肉类生产

| 表名                          | 说明                 | 行数   |
| ----------------------------- | -------------------- | ------ |
| `usda_livestock_slaughter`    | 牲畜屠宰             | 434    |
| `usda_livestock_prices`       | 牲畜价格             | 4,460  |
| `usda_meat_stats`             | 肉类统计             | 73,554 |
| `usda_meat_supply`            | 肉类供给             | 28,097 |
| `usda_weekly_meat_production` | 周度肉类产量         | 1      |
| `usda_wholesale_prices`       | 批发价格             | 7,013  |
| `usda_slaughter_*`            | 屠宰细分指标 (12 表) | 6-46   |

### USDA 乳制品

| 表名                        | 说明         | 行数   |
| --------------------------- | ------------ | ------ |
| `usda_dairy_annual`         | 年度乳制品   | 611    |
| `usda_dairy_cows_state`     | 分州奶牛存栏 | 13,888 |
| `usda_dairy_milk_prod`      | 牛奶产量     | 705    |
| `usda_dairy_milk_supply`    | 牛奶供给     | 7,862  |
| `usda_dairy_product_supply` | 乳制品供给   | 13,937 |
| `usda_dairy_situation`      | 乳制品形势   | 576    |

### 市场数据

| 表名                    | 说明             | 行数  |
| ----------------------- | ---------------- | ----- |
| `ams_lmr_cattle_prices` | AMS LMR 活牛价格 | 864   |
| `ams_lmr_boxed_beef`    | AMS LMR 盒装牛肉 | 1,152 |
| `mars_boxed_beef`       | MARS 盒装牛肉    | 949   |
| `mars_feeder_cattle`    | MARS 架子牛      | 1,585 |
| `mars_feedlot_cost`     | MARS 育肥成本    | 629   |
| `mars_weekly_slaughter` | MARS 周度屠宰    | 4,533 |
| `mars_daily_summary`    | MARS 日度汇总    | 0     |
| `mars_direct_slaughter` | MARS 直接屠宰    | 0     |

### 其他

| 表名                    | 说明              | 行数  |
| ----------------------- | ----------------- | ----- |
| `ers_feed_grains`       | ERS 饲料谷物      | 5,392 |
| `ers_livestock_outlook` | ERS 畜牧业展望    | 259   |
| `cftc_cot`              | CFTC 持仓报告     | 0     |
| `fas_gats_beef_trade`   | FAS GATS 牛肉贸易 | 0     |
| `us_drought_monitor`    | 美国干旱监测      | 8,316 |

---

## 气候/遥感 (cattle_climate.db)

**路径**: `data/cattle_global/cattle_climate.db` **表数**: 39

`cattle_climate.db` 涵盖三大类数据：**气候遥相关指数**（ENSO/PDO/IOD/NAO/SOI/MJO 等 20+ 指数）、**牧场遥感植被**（NDVI/SPEI/PDSI/GRACE）、**气象观测**（日度/月度/125km 网格）。

### 气候指数（遥相关）

| 表名           | 说明                              | 行数  |
| -------------- | --------------------------------- | ----- |
| `oni`          | Oceanic Nino Index (ENSO)         | 917   |
| `mei`          | Multivariate ENSO Index           | 570   |
| `nino_sst`     | Nino SST 海温                     | 534   |
| `nino34_bom`   | Nino3.4 BOM 数据                  | 918   |
| `nino_weekly`  | Nino 周度数据                     | 2,340 |
| `soi`          | Southern Oscillation Index        | 906   |
| `iod`          | Indian Ocean Dipole               | 918   |
| `iod_weekly`   | IOD 周度                          | 936   |
| `pdo`          | Pacific Decadal Oscillation       | 2,070 |
| `amo`          | Atlantic Multidecadal Oscillation | 2,070 |
| `nao`          | North Atlantic Oscillation        | 918   |
| `ao_aao`       | Arctic/Antarctic Oscillation      | 918   |
| `qbo`          | Quasi-Biennial Oscillation        | 937   |
| `mjo_vp200`    | MJO 200hPa 速度势                 | 3,538 |
| `olr`          | Outgoing Longwave Radiation       | 615   |
| `tna_tsa`      | Tropical N/S Atlantic SST         | 941   |
| `tni`          | Trans-Nino Index                  | 939   |
| `roni`         | Relative ONI                      | 917   |
| `pac_warmpool` | Pacific Warm Pool                 | 930   |
| `ea_wr`        | East Atlantic/Western Russia      | 918   |
| `teleconn`     | 遥相关综合                        | 918   |
| `atl_sst`      | 大西洋 SST                        | 534   |
| `whwp`         | Western Hemisphere Warm Pool      | 941   |

### 牧场遥感/植被

牧场相关表覆盖全球主要牧区的植被健康、干旱状况和气象条件：

| 表名                      | 说明                 | 行数    |
| ------------------------- | -------------------- | ------- |
| `pasture_weather_daily`   | 牧场气象日度         | 136,056 |
| `pasture_weather_monthly` | 牧场气象月度         | 4,472   |
| `pasture_weather_125`     | 牧场气象 (125km)     | 67,628  |
| `pasture_ndvi`            | 牧场 NDVI            | 4,320   |
| `gee_ndvi`                | GEE NDVI 植被指数    | 14,632  |
| `pasture_spei`            | 牧场 SPEI 干旱指数   | 4,472   |
| `pasture_drought_index`   | 牧场干旱指数（PDSI） | 4,472   |
| `grace_tws`               | GRACE 地下水储量     | 4,472   |

### 其他

| 表名            | 说明                  | 行数   |
| --------------- | --------------------- | ------ |
| `nasa_gistemp`  | NASA GISTEMP 全球温度 | 52,887 |
| `grain_futures` | 谷物期货              | 18,059 |
| `wasde_data`    | WASDE 月度报告        | 30,888 |
| `us_pdsi_state` | 美国分州 PDSI         | 23,670 |
| `omi_daily`     | OMI 日度              | 12,959 |
| `wb_pink_sheet` | 世界银行 Pink Sheet   | 4,596  |

---

## FAO (cattle_fao.db)

**路径**: `data/cattle_global/cattle_fao.db` **表数**: 7

| 表名                                         | 说明           | 行数   |
| -------------------------------------------- | -------------- | ------ |
| `fao_prices`                                 | FAO 农产品价格 | 75,509 |
| `fao_production_crops_livestock_e_areacodes` | 区域代码       | 244    |
| `fao_production_crops_livestock_e_itemcodes` | 物品代码       | 312    |
| `fao_production_crops_livestock_e_elements`  | 元素代码       | 20     |
| `fao_production_crops_livestock_e_flags`     | 标志代码       | 5      |
| `fetch_state`                                | 采集状态       | 5      |

## 关键关系

```
cattle_global.db (主库)
    ↓ 数据汇总
各国/主题 DB (独立数据库)
    ↓ 采集
外部数据源 (API/爬虫)

每个数据库均有:
  - fetch_state: 记录采集状态
  - crawl_log (主库): 采集日志汇总
```

## 采集架构

```
外部数据源
    ↓
Collector (collectors/*.py)
    ↓
Adapter (adapters/*.py)
    ↓
各国/主题 DB + cattle_global.db (主库汇总)
    ↓
API 查询层
```

## 查询示例

```sql
-- 巴西: 最近30天 CEPEA 牛价
SELECT * FROM cepea_precos
WHERE date >= date('now', '-30 days')
ORDER BY date DESC;

-- 美国: NASS 牛群存栏趋势
SELECT year, SUM(value) as total_inventory
FROM nass_cattle_data
WHERE category = 'CATTLE - INVENTORY'
GROUP BY year ORDER BY year;

-- 气候: 当前 ENSO 状态
SELECT date, value FROM oni
ORDER BY date DESC LIMIT 3;

-- FAO: 牛肉价格指数
SELECT date, value FROM fao_prices
WHERE item_code = '0111'  -- Bovine meat
ORDER BY date DESC LIMIT 10;
```
