# Global Cattle 数据源/采集器/DB表/前端引用 逐一对照报告

**排查时间**: 2026-08-02 17:14  
**排查方式**: 逐个打开 44 个 collector 源码文件提取 `_TABLES`（227 张声明表） → 逐个打开 20 个 DB 文件列出全部表（283 张实际表） → 逐个打开前端 .ts/.vue 文件提取 `tbl()` 引用（147 个唯一引用） → 三方逐条对照  

---

## 一、排查方法

### 1.1 数据来源

| 来源 | 路径 | 数量 |
|------|------|------|
| collector 源码 | `backend/.../infrastructure/collectors/*.py` | 44 个文件 |
| DB 文件 | `data/cattle_global/*.db` + `data/app/global_psd.db` | 20 个文件 |
| 前端代码 | `src/utils/cattle-global/*.ts` + `src/views/.../cattle-global/**/*.vue` | 28 个文件 |

### 1.2 对照方法

1. 逐个打开每个 collector `.py` 文件，人工解析 `_TABLES` 列表
2. 逐个打开每个 DB 文件，用 `sqlite3` 查 `sqlite_master` 获取全部表名 + `COUNT(*)` 获取行数
3. 逐个打开每个前端 `.ts`/`.vue` 文件，用正则提取 `tbl(tables, 'name')` 和 `tables['name']` 引用
4. 三方逐条对照：
   - 前端引用 → 是否在 collector `_TABLES` 中？
   - collector `_TABLES` → 是否在 DB 中存在？
   - DB 实际表 → 是否有 collector 声明？是否被前端引用？

### 1.3 总量

| 指标 | 数量 |
|------|------|
| collector 总数 | 44 |
| collector 声明表总数 | 227 |
| DB 实际表总数 | 283 |
| 前端唯一引用表总数 | 147 |
| 跨库引用（cattle_xxx__yyy / mla__yyy） | 12 |
| 本国表引用 | 135 |

---

## 二、逐 collector 声明表 vs DB 实际表对照

### 2.1 ArgentinaCollector — `argentina` → `cattle_argentina.db`

声明 23 张表，DB 中 23 张全部存在且有数据。✅ 完全匹配。

DB 中另有 7 张野生表（cattle_price 0行 / cattle_slaughter 0行 / monthly_summary 0行 / _meta_crawl 24行 / _meta_table_info 6行 / _meta_translation 74行 / fetch_state 19行），均为旧版空表或元数据表，无采集器声明。

### 2.2 AustraliaCollector — `australia` → `cattle_australia.db`

声明 3 张表：`aus_export_price_idx`(1,748行) / `aus_meat_prod_v2`(30,778行) / `aus_slaughter_v2`(35,027行)。✅ 完全匹配。

DB 中另有 11 张野生表，全部是 MLA 旧版遗留表（indicators 0行 / mla_saleyard_prices 0行 / report4_saleyard_arrivals 4,700行 / report7_global_prices 46行 / report8_us_domestic 12行 / report9_us_import 3,445行 / reports_index 0行 / saleyards 0行 / fetch_state 8行 / fetch_state_v1_backup 20行 / fetch_state_v2 39行），MLA 数据已迁移到 `cattle_mla.db`。

### 2.3 BrazilCollector — `brazil` → `cattle_brazil.db`

声明 15 张表，DB 中 15 张全部存在且有数据。✅ 完全匹配。

### 2.4 CanadaCollector — `canada` → `cattle_canada.db`

声明 11 张表，DB 中 11 张全部存在且有数据。✅ 完全匹配。

### 2.5 CFTCCOTCollector — `cftc_cot` → `cattle_usa.db`

声明 1 张表：`cftc_cot`(60行)。✅ 匹配。

### 2.6 ClimateCollector — `climate` → `cattle_climate.db`

声明 25 张表，DB 中 25 张全部存在且有数据。✅ 完全匹配。

声明列表：`ao_aao` / `mei` / `mjo_vp200` / `nao` / `nasa_gistemp` / `nino_sst` / `nino_weekly` / `olr` / `oni` / `pdo` / `qbo` / `soi` / `teleconn` / `tna_tsa` / `tni` / `whwp` / `amo` / `omi_daily` / `nino34_bom` / `atl_sst` / `ea_wr` / `iod` / `iod_weekly` / `pac_warmpool` / `roni`。

### 2.7 ComtradeCollector — `comtrade` → `cattle_comtrade.db`

声明 2 张表：`comtrade_trade`(4,845行) / `comtrade_trade_by_partner`(8,626行)。✅ 完全匹配。

### 2.8 ERSFeedGrainsCollector — `ers_feed_grains` → `cattle_usa.db`

声明 1 张表：`ers_feed_grains`(5,392行)。✅ 匹配。

### 2.9 ERSLivestockOutlookCollector — `ers_livestock_outlook` → `cattle_usa.db`

声明 1 张表：`ers_livestock_outlook`(259行)。✅ 匹配。

### 2.10 EuropeCollector — `europe` → `cattle_europe.db`

声明 8 张表，DB 中 8 张全部存在且有数据。✅ 声明表完全匹配。

**但** DB 中有 2 张表有数据但不在 `_TABLES` 声明中：

| 表名 | DB 行数 | 前端引用 | adapter 状态 |
|------|--------|---------|-------------|
| `euro_fatprot` | 2,144 | ✅ extractors-extended.ts 中 `tbl(tables, 'euro_fatprot')` | adapter 中注释"已 drop" |
| `euro_milk_price` | 11,590 | ✅ extractors-extended.ts 中 `tbl(tables, 'euro_milk_price')` | adapter 中注释"已 drop" |

这 2 张表曾经被 adapter 采集过（DB 中有数据），但代码中已标注"已 drop"。`_collect_table()` 不会维护这 2 张表的 checkpoint。前端 `tbl()` 能取到数据（空值保护：有数据返回数据，无数据返回 `[]`），图表当前不会空白，但数据不会更新。

DB 中另有 3 张野生表：`euro_pig_herds`(34,339行，猪类非牛类，adapter 已 drop) / `_fetch_state`(3行) / `crawl_checkpoint`(8行)。

### 2.11 FAOCollector — `fao` → `cattle_fao.db`

声明 5 张表，DB 中 5 张全部存在且有数据。✅ 完全匹配。

### 2.12 FASGATSCollector — `fas_gats` → `cattle_usa.db`

声明 1 张表：`fas_gats_beef_trade`(148行)。✅ 匹配。

### 2.13 FASPSDCollector — `fas_psd` → `global_psd.db`

声明 2 张表：`psd_data` / `psd_pull_log`。

DB 中 `psd_data` **不存在**，实际表名为 `psd_raw`(3,927行)。`psd_pull_log`(19行) 存在。⚠️ 表名不匹配。

不影响功能：FASPSDCollector 通过 `UsdaPsdPuller` 独立写入 `psd_raw`，前端走独立 API。

### 2.14 GeeNdviCollector — `gee_ndvi` → `cattle_climate.db`

声明 1 张表：`gee_ndvi`(14,704行)。✅ 匹配。

### 2.15 GraceCollector — `grace` → `cattle_climate.db`

声明 1 张表：`grace_tws`(4,472行)。✅ 匹配。

### 2.16 GrainFuturesCollector — `grain_futures` → `cattle_climate.db`

声明 1 张表：`grain_futures`(18,059行)。✅ 匹配。

### 2.17 IMFWEOCollector — `imf_weo` → `cattle_global.db`

声明 1 张表：`imf_weo`(480行)。✅ 匹配。

### 2.18 JapanCollector — `japan` → `cattle_japan.db`

声明 2 张表：`japan_imports`(106行) / `japan_production`(96行)。✅ 完全匹配。

### 2.19 JapanEstatCollector — `japan_estat` → `cattle_japan.db`

声明 5 张表，DB 中 5 张全部存在且有数据。✅ 完全匹配。

### 2.20 KoreaCollector — `korea` → `cattle_korea.db`

声明 2 张表：`korea_hanwoo`(96行) / `korea_imports`(105行)。✅ 完全匹配。

### 2.21 MARSCollector — `mars` → `cattle_usa.db`

声明 7 张表，DB 中 7 张全部存在且有数据。✅ 完全匹配。

### 2.22 MexicoCollector — `mexico` → `cattle_mexico.db`

声明 2 张表：`mexico_slaughter`(96行) / `mexico_exports`(103行)。✅ 完全匹配。

### 2.23 MLACollector — `mla` → `cattle_mla.db`

声明 13 张表，DB 中 12 张存在且有数据，1 张不存在。

| 声明表 | DB 行数 | 状态 |
|--------|--------|------|
| mla_indicators | 19 | ✅ |
| mla_report10_nlrs_slaughter | 7,814 | ✅ |
| mla_report1_exports | 1,507 | ✅ |
| mla_report3_slaughter_prod | 5,730 | ✅ |
| mla_report4_yardings | 45,247 | ✅ |
| mla_report5_indicators_by_indicator | 71,375 | ✅ |
| mla_report6_indicators_by_saleyard | 8,266,409 | ✅ |
| mla_report7_global_cattle | 9,399 | ✅ |
| mla_report8_us_domestic | 3,562 | ✅ |
| mla_report9_us_import | 6,678 | ✅ |
| mla_reports_index | 13 | ✅ |
| mla_saleyards | 107 | ✅ |
| **mla_saleyard_prices** | **不存在** | ❌ DB 中无此表 |

`mla_saleyard_prices` 在 DB 中不存在。`_collect_table` 查不到表时返回 `success=True`（跳过）。前端在 `SKIP_TABLES` 中（第 68 行），不会加载。无任何 extractor 引用。不影响图表展示。

DB 中另有 5 张旧版野生表（indicators 0行 / report4_saleyard_arrivals 2,000行 / report7_global_prices 4行 / reports_index 0行 / saleyards 0行），是不带 `mla_` 前缀的旧版表名。

### 2.24 NASSCattleInventoryCollector — `nass_cattle_inventory` → `cattle_usa.db`

声明 2 张表：`nass_cattle_inventory`(646行) / `nass_cattle_on_feed`(32行)。✅ 完全匹配。

### 2.25 NASSColdStorageCollector — `cold_storage` → `cattle_usa.db`

声明 1 张表：`nass_cold_storage`(4,956行)。✅ 匹配。

### 2.26 NASSPastureConditionCollector — `nass_pasture_condition` → `cattle_usa.db`

声明 1 张表：`nass_pasture_condition`(4,180行)。✅ 匹配。

### 2.27 NASSPastureCropCollector — `nass_pasture_crop` → `cattle_usa.db`

声明 1 张表：`nass_crop_progress`(51,535行)。✅ 匹配。

### 2.28 NewZealandCollector — `new_zealand` → `cattle_new_zealand.db`

声明 2 张表：`nz_livestock`(19,626行) / `nz_weekly_slaughter`(476行)。✅ 完全匹配。

### 2.29 OecdCollector — `oecd` → `cattle_global.db`

声明 1 张表：`oecd_meat_consumption`(240行)。✅ 匹配。

### 2.30 ParaguayCollector — `paraguay` → `cattle_paraguay.db`

声明 2 张表：`paraguay_slaughter`(96行) / `paraguay_exports`(103行)。✅ 完全匹配。

### 2.31 PastureNDVICollector — `pasture_ndvi` → `cattle_climate.db`

声明 1 张表：`pasture_ndvi`(4,320行)。✅ 匹配。

### 2.32 PasturePDSCollector — `pasture_pdsi` → `cattle_climate.db`

声明 1 张表：`us_pdsi_state`(23,670行)。✅ 匹配。

### 2.33 PastureSPEICollector — `pasture_spei` → `cattle_climate.db`

声明 1 张表：`pasture_spei`(4,480行)。✅ 匹配。

### 2.34 PastureWeatherCollector — `pasture_weather` → `cattle_climate.db`

声明 3 张表：`pasture_weather_daily`(136,128行) / `pasture_weather_monthly`(4,480行) / `pasture_drought_index`(4,472行)。✅ 完全匹配。

### 2.35 PastureWeather125Collector — `pasture_weather_125` → `cattle_climate.db`

声明 1 张表：`pasture_weather_125`(68,939行)。✅ 匹配。

### 2.36 SouthAfricaCollector — `south_africa` → `cattle_south_africa.db`

声明 2 张表：`south_africa_slaughter`(96行) / `south_africa_exports`(105行)。✅ 完全匹配。

### 2.37 UKCollector — `uk` → `cattle_uk.db`

声明 3 张表：`uk_deadweight_prices`(123,737行) / `uk_slaughterings`(8,495行) / `uk_retail_prices`(2,658行)。✅ 完全匹配。

### 2.38 UruguayCollector — `uruguay` → `cattle_uruguay.db`

声明 23 张表，DB 中 23 张全部存在且有数据。✅ 完全匹配。

### 2.39 USDroughtCollector — `us_drought` → `cattle_usa.db`

声明 1 张表：`us_drought_monitor`(8,322行)。✅ 匹配。

### 2.40 USACollector — `usa` → `cattle_usa.db`

声明 37 张表，DB 中 37 张全部存在且有数据。✅ 完全匹配。

### 2.41 WasdeCollector — `wasde` → `cattle_climate.db`

声明 1 张表：`wasde_data`(30,888行)。✅ 匹配。

### 2.42 WBPinkSheetCollector — `wb_pink_sheet` → `cattle_climate.db`

声明 1 张表：`wb_pink_sheet`(4,704行)。✅ 匹配。

### 2.43 AgridataCollector — `agridata` → `cattle_europe.db`

声明 6 张表，DB 中 6 张全部存在且有数据。✅ 完全匹配。

### 2.44 AMSLMRCollector — `ams_lmr` → `cattle_usa.db`

声明 3 张表：`ams_lmr_cattle_prices`(12,321行) / `ams_lmr_boxed_beef`(1,152行) / `usda_lmprs_prices`(3,181行)。✅ 完全匹配。

---

## 三、问题清单

### 🔴 前端引用但无 _TABLES 声明 — 2 张

| 表名 | DB 文件 | DB 行数 | 前端引用位置 | 影响 |
|------|---------|--------|-------------|------|
| `euro_fatprot` | cattle_europe.db | 2,144 | extractors-extended.ts `tbl(tables, 'euro_fatprot')` | 当前有数据不空白，但 adapter 已 drop，数据不会更新 |
| `euro_milk_price` | cattle_europe.db | 11,590 | extractors-extended.ts `tbl(tables, 'euro_milk_price')` | 同上 |

**详细说明**:
- `EuropeCollector._TABLES` 声明了 8 张表，不含这 2 张
- adapter (`eurostat_agri.py`) 的 datasets 列表中曾有这 2 个 dataset，代码注释标注"已 drop"
- DB 中表存在且有数据（2,144 行 / 11,590 行），说明曾经采集过
- `_collect_table()` 不会验证这 2 张表的 checkpoint
- 前端 `tbl()` 能取到数据，图表当前不空白
- **长期风险**: adapter 已 drop，不会再采集新数据，数据会逐渐过时

### 🟡 _TABLES 声明但 DB 中不存在 — 2 张

| collector | 声明表名 | DB 文件 | DB 实际表名 | DB 行数 | 影响 |
|-----------|---------|---------|-----------|--------|------|
| mla | `mla_saleyard_prices` | cattle_mla.db | 不存在 | 0 | 无。前端 SKIP_TABLES 中，无 extractor 引用 |
| fas_psd | `psd_data` | global_psd.db | `psd_raw` | 3,927 | 无。走独立路径，前端不通过 fetchCountryTables |

### 🟡 DB 中有表但无 collector 声明 — 19 张野生表

| DB 文件 | 表名 | 行数 | 前端引用 | 说明 |
|---------|------|------|---------|------|
| cattle_argentina.db | cattle_price | 0 | 否 | 旧版空表 |
| cattle_argentina.db | cattle_slaughter | 0 | 否 | 旧版空表 |
| cattle_argentina.db | monthly_summary | 0 | 否 | 旧版空表 |
| cattle_australia.db | indicators | 0 | 否 | MLA 旧版遗留 |
| cattle_australia.db | mla_saleyard_prices | 0 | 否 | MLA 旧版遗留 |
| cattle_australia.db | report4_saleyard_arrivals | 4,700 | 否 | MLA 旧版遗留 |
| cattle_australia.db | report7_global_prices | 46 | 否 | MLA 旧版遗留 |
| cattle_australia.db | report8_us_domestic | 12 | 否 | MLA 旧版遗留 |
| cattle_australia.db | report9_us_import | 3,445 | 否 | MLA 旧版遗留 |
| cattle_australia.db | reports_index | 0 | 否 | MLA 旧版遗留 |
| cattle_australia.db | saleyards | 0 | 否 | MLA 旧版遗留 |
| cattle_europe.db | euro_fatprot | 2,144 | **是** | adapter 已 drop，见上文 |
| cattle_europe.db | euro_milk_price | 11,590 | **是** | adapter 已 drop，见上文 |
| cattle_europe.db | euro_pig_herds | 34,339 | 否 | 猪类非牛类，adapter 已 drop |
| cattle_mla.db | indicators | 0 | 否 | 旧版表名 |
| cattle_mla.db | report4_saleyard_arrivals | 2,000 | 否 | 旧版表名 |
| cattle_mla.db | report7_global_prices | 4 | 否 | 旧版表名 |
| cattle_mla.db | reports_index | 0 | 否 | 旧版表名 |
| cattle_mla.db | saleyards | 0 | 否 | 旧版表名 |
| global_psd.db | china_beef_cost_benefit | 0 | 否 | 空表 |
| global_psd.db | psd_raw | 3,927 | 否 | _TABLES 声明为 psd_data |

---

## 四、问题汇总

| 问题 | 级别 | 影响 | 建议 |
|------|------|------|------|
| `euro_fatprot` 无 _TABLES 声明，adapter 已 drop | 🔴 | 数据不会更新，图表当前有数据但会过时 | 确认是否恢复采集，如不恢复则从前端移除引用 |
| `euro_milk_price` 同上 | 🔴 | 同上 | 同上 |
| `mla_saleyard_prices` _TABLES 声明但 DB 不存在 | 🟡 | 无。前端 SKIP_TABLES 跳过 | 从 _TABLES 移除声明 |
| `psd_data` _TABLES 声明但 DB 实际为 psd_raw | 🟡 | 无。走独立路径 | 将 _TABLES 改为 psd_raw |
| cattle_australia.db 7 张 MLA 旧版遗留表 | 🟡 | 无。不影响展示 | 清理旧表 |
| cattle_mla.db 5 张旧版遗留表 | 🟡 | 无 | 清理旧表 |
| cattle_europe.db euro_pig_herds 猪类残留 | 🟡 | 无 | 确认不需要后删除 |
| cattle_argentina.db 3 张旧版空表 | 🟡 | 无 | 清理空表 |
