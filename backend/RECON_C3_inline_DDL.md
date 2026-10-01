# C3 内联 DDL 测绘报告（只读勘察）

> 目标：精确测绘「业务代码内联 `CREATE TABLE`」与「migrations 接管」的全景，为 C3（业务 DDL 收口）全量铺开做准备。约束：migration runner **不接 app 启动流程**（有 `check_not_auto_wired` 测试锁死），migration 走 CLI 受控 apply。因此「收口」= 先确认某库内联 DDL 是否已被 migration 完整接管（是→删内联），未被接管→先补 migration。本报告**未修改任何文件**。

---

## 0. DB 路径推导基础（`settings.DB_DIR`）

来源 `src/shared/core/config.py:35-37, 220-238`：

| 变量                                | 默认绝对路径（`<root>` = 项目根） | 含义               |
| ----------------------------------- | --------------------------------- | ------------------ |
| `DB_DIR_APP`（即向后兼容 `DB_DIR`） | `<root>/data/app`                 | 应用业务库目录     |
| `DB_DIR_CRAWLER`                    | `<root>/data/crawler`             | 爬虫原始数据目录   |
| `DB_DIR_CATTLE_GLOBAL`              | `<root>/data/cattle_global`       | 全球活牛数据源目录 |

- 各 app 经典写法：`_DB_DIR = Path(settings.DB_DIR)` → `self._conn = sqlite3.connect(self._DB_DIR / "xxx.db")`（`settings.DB_DIR == DB_DIR_APP`）。
- `cattle_global` 各源通过 `settings.DB_PATHS[source_name]` 解析到 `DB_DIR_CATTLE_GLOBAL / "cattle_<source>.db"`（`config.py:407-473`，`source_catalog.py:209-211`）。
- migration 库键 = `data/` 相对路径去 `.db`（`runner.py:167-174`）。例：`migrations/app/iam/0001_init.sql` → `data/app/iam.db`；`migrations/cattle_global/cattle_usa/0001_init.sql` → `data/cattle_global/cattle_usa.db`。

---

## 1. 全景总览（按 DB 文件）

| DB 文件 | 完整解析路径 | 归属 app（共享标注） | 内联表数 | migration 目录 | 风险评级 |
| --- | --- | --- | --- | --- | --- |
| `unified.db` | `data/app/unified.db` | **共享**：crm / monitor / code_generator / backtest / market_data / shared.core.alert_scheduler_utils | 11+ | **无**（无 `app/unified` 目录） | 🔴 **shared + gap** |
| `iam.db` | `data/app/iam.db` | iam | 5 | `app/iam` | 🟡 **gap**（`iam_fields` 未覆盖） |
| `datacenter.db` | `data/app/datacenter.db` | datacenter | 0（已移除） | `app/datacenter` | 🟢 **already-done** |
| `profit_analysis.db` | `data/app/profit_analysis.db` | business | 2 | `app/profit_analysis` | 🟢 **clean** |
| `beef.db` | `data/app/beef.db` | crawler(aafc) | 1 | `app/beef` | 🟢 **clean** |
| `beef_cattle_articles.db` | `data/crawler/beef_cattle_articles.db` | beef_crawler | 14 | `crawler/beef_cattle_articles` | 🟢 **clean** |
| `market_prices.db` | `data/app/market_prices.db` | crawler(controllers) / business_crawler(beeftochina,niuxiaohao) | 2 | `app/market_prices` | 🟢 **clean** |
| `wechat_oa.db` | `data/crawler/wechat_oa.db` | crawler(controllers) / business_crawler(niuxiaohao) | 1 | `crawler/wechat_oa` | 🟢 **clean** |
| `mooket_products.db` | `data/crawler/mooket_products.db` | business_crawler(mooket) | 3 | `crawler/mooket_products` | 🟢 **clean** |
| `roujiaosuo_products.db` | `data/crawler/roujiaosuo_products.db` | business_crawler(roujiaosuo) | 1 | `crawler/roujiaosuo_products` | 🟢 **clean** |
| `market_insight.db` | `data/app/market_insight.db` | market_insight | 2 | `app/market_insight` | 🟢 **clean** |
| `global_psd.db` | `data/app/global_psd.db` | crawler(cattle_global.fas_psd / GlobalPsdRepository) | 4 | `app/global_psd` | 🟢 **clean** |
| `cattle_global_jobs.db` | `data/cattle_global_jobs.db` | crawler(cattle_global.job_manager) | 1 | `cattle_global_jobs` | 🟢 **clean** |
| `cattle_<source>.db`（17 个） | `data/cattle_global/cattle_*.db` | crawler.cattle_global（各源） | ~105 静态 | `cattle_global/cattle_*` | 🟢 **clean（静态）/ 🟡 gap（动态表）** |
| `customer_management.db` | `data/app/customer_management.db` | 无 app 内联写入（仅 migration） | 0 | `app/customer_management` | ⚪ migration-only（见注） |
| `base_data.db` | `data/app/base_data.db` | 无 app 内联写入 | 0 | `app/base_data` | ⚪ migration-only |
| `article_management.db` | `data/app/article_management.db` | 无 app 内联写入 | 0 | `app/article_management` | ⚪ migration-only |
| `logs.db` | `data/app/logs.db` | 无 app 内联写入 | 0 | `app/logs` | ⚪ migration-only |
| `shipping_freight.db` | `data/app/shipping_freight.db` | 无生产内联（仅 tests 内联） | 0 | `app/shipping_freight` | 🟢 already-done（生产无内联） |
| `scheduler/scheduler.db` | `data/scheduler/scheduler.db` | scheduler 模块已于 2026-07-31 移除 | 0 | `scheduler/scheduler` | ⚪ 疑似孤儿（见注） |

---

## 2. 🟢 CLEAN 组（独占库 + migration 已完整接管 → 内联可直接删）

> 安全判定前提：该库已 `baseline` 过对应 migration（或空库已 `apply`）。删除内联 `CREATE TABLE` 后 schema 唯一来源即 migration。

### 2.1 `profit_analysis.db`（`data/app/profit_analysis.db`）

- 归属：business（`repositories.py:54,189` → `DB_DIR / "profit_analysis.db"`）
- 内联表：`business_records`（`:61`）、`drafts`（`:196`）
- migration `app/profit_analysis/0001_init.sql` 覆盖：`profit_records`、`business_records`、`drafts` ✅
- **结论**：`business_records`/`drafts` 已被完整接管，内联可删（migration 的 `profit_records` 为额外表，本就无内联）。

### 2.2 `beef.db`（`data/app/beef.db`）

- 归属：crawler / `aafc_news_crawler.py:264`（`repo._get_connection()` → `crawler/infrastructure/repositories.py:64` → `DB_DIR_APP / "beef.db"`）
- 内联表：`articles`（`aafc_news_crawler.py:267`）
- migration `app/beef/0001_init.sql`：`articles` ✅
- **结论**：内联 `articles` 可删。

### 2.3 `beef_cattle_articles.db`（`data/crawler/beef_cattle_articles.db`）

- 归属：beef_crawler（所有 db_modules 连 `config.DB_PATH` = `DB_DIR_CRAWLER / "beef_cattle_articles.db"`，`config.py:70`）
- 内联表（均经 `CREATE TABLE IF NOT EXISTS`）：
  - `filter_db.py:23 keyword_groups`、`filter_db.py:35 spider_filter_config`
  - `monitor_db.py:28 monitor_enterprises`、`monitor_db.py:49 monitor_progress`、`monitor_db.py:68 monitor_change_records`、`monitor_db.py:82 monitor_schedule_config`、`monitor_db.py:140 monitor_enterprises_new`
  - `system_db.py:75 db_meta`、`system_db.py:88 scheduler_config`、`system_db.py:103 crawl_logs`、`system_db.py:112 spider_schedule`、`system_db.py:124 crawl_progress`、`system_db.py:136 spider_crawl_state`
  - `wechat_db.py:22 wechat_config`、`wechat_db.py:34 wechat_accounts`
- migration `crawler/beef_cattle_articles/0001_init.sql` 覆盖：`articles`、`scheduler_config`、`crawl_logs`、`wechat_config`、`wechat_accounts`、`articles_archive`、`spider_schedule`、`crawl_progress`、`spider_crawl_state`、`monitor_schedule_config`、`monitor_change_records`、`monitor_progress`、`keyword_groups`、`spider_filter_config`、`db_meta`、`monitor_enterprises`、`monitor_enterprises_new` ✅（全部命中）
- 另有 `0002_mv_article_source_stats.sql`（`mv_article_source_stats`）。
- **结论**：全部静态内联表已被 0001 接管（含 `monitor_enterprises_new`），内联可整批删。`articles`/`articles_archive` 由 migration 独占（beef_crawler 的 `article_db.py` 无内联 DDL，走 ORM/migration）。

### 2.4 `market_prices.db`（`data/app/market_prices.db`）

- 归属：crawler `controllers_wechat_prices.py:97/193/268`（`MARKET_PRICES_DB`=`DB_DIR_APP/market_prices.db`）、business_crawler `beeftochina/crawler.py:151/164`（传 `MARKET_PRICES_DB`）、`niuxiaohao/crawler.py:56/768/772/800/960`（`DB_PATH`）
- 内联表：`products`（controllers:35；beeftochina:151；niuxiaohao:772）、`prices`（controllers:50；beeftochina:164；niuxiaohao:800）
- migration `app/market_prices/0001_init.sql`：`products`、`prices`、`mooket_macro_data` ✅
- **结论**：内联 `products`/`prices` 可删（`mooket_macro_data` 由 mooket 内联，见 2.8）。

### 2.5 `wechat_oa.db`（`data/crawler/wechat_oa.db`）

- 归属：crawler `controllers_wechat_oa_prices.py:37/101/179/258`（`WECHAT_OA_DB`=`DB_DIR_CRAWLER/wechat_oa.db`）、business_crawler `niuxiaohao/crawler.py:58/837/840/994`（`WECHAT_OA_DB`）
- 内联表：`wechat_oa_prices`（controllers:37；niuxiaohao:840）
- migration `crawler/wechat_oa/0001_init.sql`：`wechat_oa_prices` ✅
- **结论**：内联可删。

### 2.6 `mooket_products.db`（`data/crawler/mooket_products.db`）

- 归属：business_crawler `mooket_db.py:97/131`（`MOOKET_DB`=`DB_DIR_CRAWLER/mooket_products.db`）、`mooket_macro_data.py:338`
- 内联表：`products`（mooket_db:97）、`prices`（mooket_db:131）、`mooket_macro_data`（mooket_macro_data:338）
- migration `crawler/mooket_products/0001_init.sql`：`products`、`prices`、`mooket_macro_data` ✅
- **结论**：内联可删。

### 2.7 `roujiaosuo_products.db`（`data/crawler/roujiaosuo_products.db`）

- 归属：business_crawler `roujiaosuo/crawler.py:431`（`ROUJIAOSUO_DB`=`DB_DIR_CRAWLER/roujiaosuo_products.db`）
- 内联表：`products`（roujiaosuo/crawler.py:431）
- migration `crawler/roujiaosuo_products/0001_init.sql`：`products` ✅
- **结论**：内联可删。

### 2.8 `market_insight.db`（`data/app/market_insight.db`）

- 归属：market_insight（`domain/constants.py:48 MARKET_INSIGHT_DB_FILE = get_db_path("market_insight.db")`；`history_table_sync.py:40/451`、`performance_logger.py:59/61`）
- 内联表：`market_import_monthly`（`history_table_sync.py:46`）、`model_performance_log`（`performance_logger.py:27`）
- migration `app/market_insight/0001_init.sql`：`market_insight_mofcom`、`market_insight_huiyi`、`market_insight_customs`、`model_performance_log`、`market_import_monthly`、`insight_user_states` ✅（两个内联表均在）
- **结论**：内联可删（其余 4 表本就无内联）。

### 2.9 `global_psd.db`（`data/app/global_psd.db`）

- 归属：crawler.cattle_global `global_psd_db.py`（`DB_PATH_GLOBAL_PSD`），由 `GlobalPsdRepository` 管理（source `fas_psd`）
- 内联表：`psd_countries`（`:27`）、`psd_commodities`（`:39`）、`psd_raw`（`:48`）、`psd_pull_log`（`:68`）
- migration `app/global_psd/0001_init.sql`：上述 4 表 + `china_beef_cost_benefit`、`_fetch_state`、`crawl_checkpoint` ✅
- **结论**：4 个内联表已被接管，可删；额外 3 表为 migration 独占。

### 2.10 `cattle_global_jobs.db`（`data/cattle_global_jobs.db`）

- 归属：crawler.cattle_global `job_manager.py:101/112`（`_data_dir / "cattle_global_jobs.db"`）
- 内联表：`jobs`（job_manager.py:112）
- migration `cattle_global_jobs/0001_init.sql`：`jobs` ✅
- **结论**：内联可删。

### 2.11 `datacenter.db`（`data/app/datacenter.db`）— already-done

- 归属：datacenter（`repositories.py:54/214/363` → `DB_DIR/datacenter.db`）
- 内联表：**已移除**。`repositories.py:58` 注释明确 `Inline CREATE TABLE removed in C3 consolidation.`；`tests/conftest.py:3` 说明 schema 唯一来源是 migration。
- migration `app/datacenter/0001_init.sql`：`data_sources`、`data_tables`、`data_sync_tasks` ✅
- **结论**：无内联 DDL 残留，已收口完成（标杆样例）。

---

## 3. 🟡 GAP 组（migration 未完整覆盖，需先补 migration）

### 3.1 `iam.db`（`data/app/iam.db`）

- 归属：iam（`repositories.py:51/250/388/524/734` → `DB_DIR/iam.db`）
- 内联表（5 个）：
  - `iam_users`（`:59`）、`iam_roles`（`:258`）、`iam_permissions`（`:396`）、`iam_field_perms`（`:532`）、`iam_fields`（`:742`）
- migration `app/iam/0001_init.sql` 覆盖：`iam_field_perms`、`iam_users`、`iam_roles`、`iam_permissions` ✅
- **缺口**：`iam_fields`（`repositories.py:742`，且被 `:773/780/791/836/843` 实际读写）→ **未被任何 migration 覆盖**。
- **处置**：先补 `app/iam/0002_iam_fields.sql`（捕获 `iam_fields` 列定义），`baseline` 到 `iam.db`，再删 `repositories.py:742` 内联。其余 4 表内联可立即删。

### 3.2 `unified.db`（`data/app/unified.db`）— 🔴 **shared + gap（最高优先级风险）**

- **共享库**：被 5+ app 共用，爆破半径最大：
  - crm → `customers`（`:45`）、`contacts`（`:223`）、`customer_categories`（`:371`）（`repositories.py:38/216/364` 连 `DB_DIR/unified.db`）
  - monitor → `monitor_alerts`（`:99`）、`monitor_metrics`（`:239`、`:260`）（`repositories.py:86`、`alert_repository.py:32`）
  - code_generator → `gen_configs`（`:44`）、`gen_histories`（`:210`）（`repositories.py:36/203` → `DB_DIR/unified.db`）
  - backtest → `break_even_scenarios`（`break_even_repository.py:19/26/80`，`get_db_path("unified.db")`）
  - market_data → `dict_types`（`dict_repository.py:204`）、`dict_items`（`:213`）（`get_db_path("unified.db")`）
  - shared.core.alert_scheduler_utils（`:26` 连 `unified.db`，但**只查询不建表**）
- **关键缺口**：**整个 `unified.db` 没有任何 migration 目录**（无 `src/db/migrations/app/unified/`）。所有上述内联表均**无任何 migration 接管**。
- **处置（高爆破半径，需极端谨慎）**：
  1. 先测绘 `unified.db` 实库，枚举全部表（含上述 + 可能其它），作者 `app/unified/0001_init.sql` 一次捕获**所有**表（跨 crm/monitor/code_generator/backtest/market_data 全部内联定义）。
  2. 在**所有**引用 `unified.db` 的 app 测试/集成环境先 `baseline` 验证。
  3. 分批删除各 app 的内联 DDL（建议按 app 逐个，而非一次性）。
  4. 因共享，任一 app 的 migration baseline 失败都会影响其它 app → 必须先行 schema 比对（`--status` 空跑 + 实库 `sqlite_master` 对照）。
- **注意**：存在**孤儿 migration 风险对比** —— `app/customer_management`（`企查查基础数据`、`客户档案列表`）与 crm 实际写入 `unified.db` 的 `customers/contacts/customer_categories` 是**不同表/不同库**，勿混淆。`unified.db` 的收口表应以 crm 实际内联为准，不要用 `customer_management` migration 顶替。

---

## 4. 🔴 SHARED 组（共享库专项）

仅 `unified.db`（见 3.2）。它是唯一被多 app 共用的、且无 migration 覆盖的业务库。其余共享情形：

- `cattle_usa.db` 被 usa / mars / ams*lmr / ers*\_ / nass\_\_ / fas_gats / cftc / cold_storage / us_drought / exchange_rate 多**源**共用，但属 cattle_global 体系，已由 `cattle_global/cattle_usa/0001` 统一接管（见第 5 节），风险可控。
- `cattle_climate.db` 被 climate / grain*futures / pasture*\* / wasde / grace / wb_pink_sheet 等多源共用，同样已由 `cattle_global/cattle_climate/0001` 接管。
- `cattle_europe.db` 被 europe / agridata 共用，已接管。
- `cattle_australia.db` 被 australia / mla 共用，已接管。

这些「多源共库」在 cattle_global 体系内已被单 migration 收口，不计入「shared 风险」——它们的问题是「动态表」而非「无 migration」。

---

## 5. cattle*global 专项（17 个 `cattle*\*.db`+`cattle_global_jobs.db`）

### 5.1 覆盖结论

每个 `cattle_<source>.db` 都有对应 `migrations/cattle_global/cattle_<source>/0001_init.sql`，该 0001 是 **G04 从实库捕获的基线**，已覆盖该库内所有**静态**内联表。另有 `0002_fetch_state_v2.sql` 在各库标准化 `fetch_state_v2`（替换旧 `fetch_state`）。

**因此：cattle_global 的静态内联 `CREATE TABLE` 已全部被 0001 接管 → 可删**（前提是先对该库 `baseline`/`apply` 0001+0002）。

### 5.2 各库静态内联表（代表性 file:line，均已 0001 覆盖）

| DB 文件 | 内联静态表（file:line） | migration |
| --- | --- | --- |
| `cattle_argentina.db` | `mag_meta`（argentina_mag.py:87, :381）、`crawl_checkpoint`/`_fetch_state`（base_collector.py:1274 / incremental_utils.py:56） | `cattle_global/cattle_argentina/0001` + `0002` |
| `cattle_australia.db` | `fetch_state`（australia_abs.py:67）、`fetch_state_v2`（australia_mla.py:355）、`mla_reports_index`（:823）、`mla_saleyards`（:826）、`mla_indicators`（:830） | 同上 |
| `cattle_brazil.db` | `cepea_precos`（brazil_cepea.py:203）、`fetch_state`（brazil_secex.py:142）、`secex_trade`（:160）、`b3_beef_stocks`（b3_beef_stocks_adapter.py:233）、`ibge_cattle_hides`（brazil_ibge.py:215） | 同上 |
| `cattle_canada.db` | `fetch_state`（canada_adapter.py:179）、`canada_federal_slaughter_weekly`（canada_slaughter_adapter.py:197）、`canada_federal_slaughter_monthly`（:221） | 同上 |
| `cattle_climate.db` | `fetch_state`（pasture_pdsi.py:153 / pasture_soil_moisture.py:88 / pasture_weather_adapter.py:329）、`grain_futures`（grain_futures_adapter.py:94）、`pasture_weather_daily`（:293）、`pasture_weather_monthly`（:304）、`pasture_drought_index`（:317）、`pasture_soil_moisture`（pasture_soil_moisture.py:76）、`us_pdsi_state`（pasture_pdsi.py:142）、`pasture_spei`（pasture_spei.py:67）、`pasture_weather_125`（pasture_weather_125_adapter.py:197）、`wb_pink_sheet`（wb_pink_sheet.py:82）、`wasde_data`（wasde_handler.py:27 / wasde_collector.py:42）、`grace_tws`（grace_adapter.py:123）、`mjo_rmm`（climate_adapter.py:1560） | 同上 |
| `cattle_comtrade.db` | `fetch_state`（comtrade_adapter.py:664, :828）、`comtrade_trade`（:650）、`comtrade_trade_by_partner`（:845） | 同上 |
| `cattle_europe.db` | `fetch_state`（eurostat_agri.py:149 / eurostat_comext.py:145, :587）、`agridata_beef_prices`（agridata_adapter.py:685）、`agridata_cereal_prices`（:706）、`agridata_pigmeat_prices`（:726）、`agridata_sheep_prices`（:742）、`agridata_dairy_prices`（:758 / agridata_extra.py:52）、`agridata_raw_milk_prices`（:773 / agridata_extra.py:67）、`agridata_taxud_import`（:788）、`comext_beef_trade`（eurostat_comext.py:280）、`euro_beef_trade`（:512） | 同上 |
| `cattle_fao.db` | `faostat_trade`（faostat_adapter.py:324） | 同上 |
| `cattle_global.db` | `imf_weo`（imf_weo.py:79） | `cattle_global/cattle_global/0001` |
| `cattle_japan.db` | `japan_estat_slaughter`（japan_estat.py:497）、`japan_estat_production`（:510）、`japan_estat_price`（:526）、`japan_estat_inventory`（:539）、`japan_estat_trade`（:551）、`japan_imports`（japan_maff.py:36） | `cattle_global/cattle_japan/0001` + `0002` |
| `cattle_korea.db` | `korea_hanwoo`（korea_krei.py:62）、`korea_imports`（:77） | `cattle_global/cattle_korea/0001` + `0002` |
| `cattle_mexico.db` | `mexico_slaughter`（mexico_senasica.py:46 / mexico_siap_scraper.py:72）、`mexico_exports`（mexico_senasica.py:62） | `cattle_global/cattle_mexico/0001` + `0002` |
| `cattle_new_zealand.db` | （仅 `_fetch_state`/`crawl_checkpoint` 共享表 + 动态表，见 5.3） | `cattle_global/cattle_new_zealand/0001` + `0002` |
| `cattle_paraguay.db` | `paraguay_slaughter`（paraguay_senacsa.py:54）、`paraguay_exports`（:68） | `cattle_global/cattle_paraguay/0001` + `0002` |
| `cattle_uk.db` | `_uk_cache`（uk_defra.py:226） | `cattle_global/cattle_uk/0001` + `0002` |
| `cattle_uruguay.db` | `fetch_state`（uruguay_adapter.py:294）、`ine_ipc`（:2991） | `cattle_global/cattle_uruguay/0001` + `0002` |
| `cattle_usa.db` | `usda_weekly_meat_production`（mars_adapter.py:853）、`ers_feed_grains`（ers_feed_grains_adapter.py:69）、`ers_livestock_outlook`（:68）、`us_drought_monitor`（us_drought_monitor_adapter.py:63）、`nass_cattle_inventory`（nass_cattle_inventory_adapter.py:137）、`nass_cold_storage`（nass_cold_storage_adapter.py:70）、`nass_cattle_on_feed`（:157）、`nass_crop_progress`（nass_pasture_crop_adapter.py:123）、`nass_pasture_condition`（:300）、`mars_boxed_beef`（mars_adapter.py:107）、`mars_feeder_cattle`（:131）、`mars_weekly_slaughter`（:155）、`mars_feedlot_cost`（:176）、`ams_lmr_cattle_prices`（usda_ams_lmr.py:87）、`ams_lmr_boxed_beef`（:108）、`ams_lmr_boxed_beef_cuts`（:131,:166）、`ams_lmr_sections`（:150）、`usda_lmprs_prices`（:187）、`cftc_cot`（cftc_cot_adapter.py:91）、`fas_gats_beef_trade`（fas_gats.py:123）、`exchange_rate`（exchange_rate_sync.py:31）、`_downloaded_files`（usa_adapter.py:132）、`fetch_state`（cftc_cot/fas_gats 处） | `cattle_global/cattle_usa/0001` + `0002` |

> 说明：`crawl_checkpoint`（base_collector.py:1274）、`_fetch_state`（incremental_utils.py:56）是**跨源共享辅助表**，写入每个源各自的 DB，已在各库 0001 中统一创建，可删内联。

### 5.3 🟡 动态（运行时 f-string）建表 —— 真实缺口 / 需单独处理（共 ~20 处，非 0001 捕获）

这些用 `{table_name}`/`{safe_table}`/`{tmp}`/`{NZMB_TABLE}`/`{col_defs}` 在运行时拼表名，**不在 0001 快照内**，属 genuine gap。按「收口目标」分类：

| 文件:行 | 动态表 | 归属 DB | 处置建议 |
| --- | --- | --- | --- |
| `argentina_ipcva.py:885` | `"{table_name}"` | cattle_argentina | 若表名有限集合 → 补 0002 静态化；否则保留运行时建表（标注为 dynamic-allowed） |
| `argentina_mag.py:1217` | `"{table_name}"` | cattle_argentina | 同上 |
| `argentina_magyp.py:684` | `"{table_name}"` | cattle_argentina | 同上 |
| `australia_mla.py:895` | `"{safe_tmp}"` | cattle_australia | 临时表，建议改 `CREATE TEMPORARY` 或排除收口 |
| `australia_mla.py:955` | `"{safe_table}"` | cattle_australia | 限已知表集合 → 静态化补 0002 |
| `brazil_ipea.py:62` | `"{table_name}"` | cattle_brazil | 同上 |
| `canada_adapter.py:138` | `"{table_name}"` | cattle_canada | 同上 |
| `climate_adapter.py:1486`、`:1530` | `"{table_name}"` | cattle_climate | 同上 |
| `agridata_adapter.py:812` | `"{table_name}"` | cattle_europe | 同上 |
| `eurostat_agri.py:512` | `"{table}"` | cattle_europe | 同上 |
| `eurostat_herds.py:195` | `"{table_name}"` | cattle_europe | 同上 |
| `faostat_adapter.py:109`、`:110` | `"{table}"`/`"{tmp}"` | cattle_fao | 同上（含 tmp 临时表） |
| `new_zealand_adapter.py:407`（NZMB）、`:543` | `"{NZMB_TABLE}"`/`"{table_name}"` | cattle_new_zealand | 同上 |
| `uruguay_adapter.py:556` | `"{safe_table}"` | cattle_uruguay | 同上 |
| `remaining_sources.py:449` | `"{table_name}"` | 多源 | 运行时反射建表，建议排除收口或补枚举 |

### 5.4 `fetch_state` → `fetch_state_v2` 过渡

- 旧 `fetch_state`：多 adapter 仍内联（如 australia*abs.py:67、brazil_secex.py:142、canada_adapter.py:179、comtrade_adapter.py:664/828、eurostat*_.py、fas*gats.py:164、pasture*_.py、uruguay_adapter.py:294）。
- 新 `fetch_state_v2`：由各库 `0002_fetch_state_v2.sql` 创建（已被迁移接管）。
- **判定**：旧 `fetch_state` 内联已被 0001 接管 → 可删内联；但系统正迁 `v2`，属 schema 演进（非 C3 内联删除范围），建议在删除内联 `fetch_state` 前确认运行路径已切到 `fetch_state_v2`，避免误删仍在用的建表。

---

## 6. ⚪ migration-only / 孤儿迁移（无可删内联，但需核实）

以下 DB 在 `src/apps` 中**未发现任何生产内联 `CREATE TABLE`**（仅 migration 拥有 schema）。C3 的「删内联」对其无动作，但需确认这些 migration 是否仍对应在用库，避免误留死迁移：

- `customer_management.db`（`app/customer_management`，表`企查查基础数据`/`客户档案列表`）：代码无引用 → **疑似孤儿**（crm 实际写 `unified.db`）。建议在 unified 收口时一并澄清，勿误用此 migration 顶替。
- `base_data.db`（`app/base_data`，`payment_banks`/`products`/`countries`/`categories`/`tax_rates`/`currencies`）：被 `market_data/base_data_service.py`、`system/api/base_data_router.py` 经 `db_path.py` 引用（需确认是否连 `base_data.db`）。若确为在用库且无内联 → 已收口。
- `article_management.db`（`app/article_management`，`articles`/`categories`/`tags`/`trash`/`comments`）：代码无内联引用（beef_crawler 的 articles 在 `beef_cattle_articles.db`）。核实是否仍被某服务使用。
- `logs.db`（`app/logs`，10 张日志表）：代码无内联引用 → 已收口或孤儿，核实。
- `shipping_freight.db`（`app/shipping_freight`）：生产无内联（仅 `shipping/tests/*.py` 内联，测试用）→ 已收口。
- `scheduler/scheduler.db`（`scheduler/scheduler`，`scheduled_tasks`/`worker_jobs`）：scheduler 模块 2026-07-31 已移除（`config.py:232` 注释）→ **疑似孤儿迁移**，核实后可清理。

---

## 7. 建议铺开顺序（从最安全 clean 库开始）

> 通用前置：每个库在删内联前，必须先 `python -m backend.src.db.migrations.runner --db <path> --baseline`（存量库记账）或 `--apply`（空库），并用 `--status` 空跑 + 实库 `sqlite_master` 比对，确认 migration 已落地。

1. **第 1 批（最安全，独占库 + 0001 已完整接管，纯删内联）**：
   - `datacenter.db`（已是标杆，验证流程）
   - `profit_analysis.db`、`beef.db`、`beef_cattle_articles.db`、`market_prices.db`、`wechat_oa.db`、`mooket_products.db`、`roujiaosuo_products.db`、`market_insight.db`、`global_psd.db`、`cattle_global_jobs.db`
   - 动作：baseline → 删除对应 app 内联 `CREATE TABLE`（含 `CREATE INDEX` 若有）→ 跑测试。

2. **第 2 批（cattle_global 静态表批量收口）**：
   - 17 个 `cattle_*.db`：逐个 `baseline` 0001+0002 → 删除各 adapter 静态内联 `CREATE TABLE`（保留 5.3 动态表与 `fetch_state` 过渡判定）。
   - 优先从已 SKIP 风险低的源（如 `cattle_japan`/`cattle_korea`/`cattle_mexico`/`cattle_paraguay`/`cattle_uk` 表少）开始。

3. **第 3 批（GAP：先补 migration 再删）**：
   - `iam.db`：补 `app/iam/0002_iam_fields.sql` → baseline → 删 `iam_fields` 内联（其余 4 表同第 1 批处理）。

4. **第 4 批（最高风险 SHARED，留到最后、单独评审）**：
   - `unified.db`：作者 `app/unified/0001_init.sql` 捕获**全部**共享表 → 在 crm/monitor/code_generator/backtest/market_data 全测试矩阵 `baseline` → 分批（按 app）删内联。必须经过 schema 比对与回滚演练，因其爆破半径覆盖 5+ app。

5. **收尾（孤儿迁移清理）**：
   - 核实并清理 `customer_management`/`base_data`/`article_management`/`logs`/`scheduler` 中确认不再使用的 migration（与 unified 收口协同）。

### 关键提醒

- **cattle_global 动态表（5.3）与 `fetch_state→v2` 过渡**是 cattle_global 收口的真正难点，不是「删内联」而是「要不要静态化/演进」，需单独决策，不要一刀切删除。
- **`unified.db` 是整个 C3 的最大风险点**：无 migration + 多 app 共享，必须最先做 schema 捕获与基线，绝不能第一步就动。
- 所有 `migrations/` 目录已就绪（含 `0002_fetch_state_v2` 标准件），runner 与 `check_not_auto_wired` 测试已锁死自动执行——铺开时严格走 CLI 受控 apply/baseline。
