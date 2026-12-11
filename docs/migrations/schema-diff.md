# DDL 建表点盘点与漂移裁决（G01a + G01b）

生成日期：2026-09-26 ｜ 任务 G01a+G01b ｜ 负责：gstack-investigator ｜ 全程只读

> 方法：静态扫描 `backend/`、`scripts/`、`src/` 下全部 `.py` 的 `CREATE TABLE`，用内存库让 SQLite 自行解析列集（动态拼接的 DDL 解析失败即归入「无法静态比对」，不误报漂移）；再以只读 URI `file:<path>?mode=ro` 打开 `data/` 下全部库做逆向比对。**未对任何库执行 ALTER/CREATE/写入。**

## 0. 执行摘要与 go/no-go

- 代码建表点 **249 处**，涉及 **148 张表名**，覆盖 **41 个非空库**（`data/` 下共 49 个 .db，其中 8 个 0 字节/不可读）。
- 分类：source **172** / test 61 / script 16；`IF NOT EXISTS` 215 处，裸 `CREATE TABLE` 34 处；动态拼接 10 处。
- 被 ≥2 份代码 DDL 声明的同名表：**40 张**；其中**代码内部就列集不一致**的：**14 张**（含测试/脚本多形态）。
- 代码有表 / 实库全无：**4 张**（仅计入 source；含 test/script 共 10 张）。
- 实库有表 / 代码无建表点：**241 张**（运行时动态建表或历史遗留）。

**go / no-go 结论**：**有条件 go** —— 按库分批迁到 `migrations/` 可行（建议 3 批，见 §6）。真正阻塞收口的是**多国 crawler 库里大量同名表 + 运行时动态建表**：`products`/`prices`/`articles`/`mooket_macro_data` 等同名表在不同库里形状不同（含 CJK 列名、22–24 列变体），必须**先裁决「按库拆表」还是「统一形状」**，否则迁移脚本无法写。

## 1. 建表点总量与分布（G01b 问题 1）

总量：**249 处** `CREATE TABLE`（含 test=61、script=16）。

### 1.1 按文件分布（source，建表点最多的 30 个文件）

| # 建表点 | 文件 |
| --- | --- |
| 7 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py` |
| 6 | `backend/src/shared/core/logs.py` |
| 6 | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/system_db.py` |
| 6 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py` |
| 5 | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py` |
| 5 | `backend/src/apps/crawler/cattle_global/api/climate_extra.py` |
| 5 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/japan_estat.py` |
| 5 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/mars_adapter.py` |
| 5 | `backend/src/apps/iam/infrastructure/repositories.py` |
| 4 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py` |
| 4 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_weather_adapter.py` |
| 4 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py` |
| 4 | `backend/src/apps/crawler/cattle_global/infrastructure/db/global_psd_db.py` |
| 4 | `backend/src/shared/repositories/logs_repository.py` |
| 3 | `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py` |
| 3 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py` |
| 3 | `backend/src/apps/crm/infrastructure/repositories.py` |
| 3 | `backend/src/apps/datacenter/infrastructure/repositories.py` |
| 3 | `backend/src/apps/monitor/infrastructure/repositories.py` |
| 2 | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/filter_db.py` |
| 2 | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/wechat_db.py` |
| 2 | `backend/src/apps/business/infrastructure/repositories.py` |
| 2 | `backend/src/apps/business_crawler/infrastructure/crawlers/beeftochina/crawler.py` |
| 2 | `backend/src/apps/business_crawler/infrastructure/crawlers/mooket/mooket_db.py` |
| 2 | `backend/src/apps/crawler/api/controllers_wechat_prices.py` |
| 2 | `backend/src/apps/code_generator/infrastructure/repositories.py` |
| 2 | `backend/src/apps/crawler/cattle_global/api/agridata_extra.py` |
| 2 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/nass_pasture_crop_adapter.py` |
| 2 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_pdsi_adapter.py` |
| 2 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_soil_moisture_adapter.py` |

> 110/187 个 source 建表点集中在 `backend/src/apps/crawler/cattle_global/`（多国采集 adapter），这是 DDL 收口的主战场。

### 1.2 按库聚合：每个库有哪些「带代码建表点」的表

> 说明：源文件→目标库的映射由两种途径确定：(a) 文件内显式 `.db` 字面量；(b) `cattle_global` adapter 的国别命名。部分库由运行时按国家/站点参数化决定（无法静态唯一映射），此类表归入 `data/cattle_global/*` 合集。

| 库 | 表数 | 其中有代码建表点 | 有 ≥2 建表点的表 |
| --- | --- | --- | --- |
| `data/app/article_management.db` | 5 | 2 | 1 |
| `data/app/backups/unified_backup_before_biz_req_no_20260912.db` | 59 | 16 | 3 |
| `data/app/base_data.db` | 6 | 5 | 1 |
| `data/app/beef.db` | 1 | 1 | 1 |
| `data/app/customer_management.db` | 2 | 0 | 0 |
| `data/app/datacenter.db` | 3 | 3 | 0 |
| `data/app/global_psd.db` | 7 | 6 | 0 |
| `data/app/iam.db` | 4 | 4 | 1 |
| `data/app/logs.db` | 10 | 8 | 3 |
| `data/app/market_insight.db` | 6 | 2 | 1 |
| `data/app/market_prices.db` | 3 | 3 | 3 |
| `data/app/overseas_live_cattle.db` | 0 | 0 | 0 |
| `data/app/profit_analysis.db` | 3 | 2 | 0 |
| `data/app/shipping_freight.db` | 4 | 3 | 2 |
| `data/app/unified.db` | 62 | 16 | 3 |
| `data/cattle_global/_ibge_tmp.db` | 18 | 5 | 2 |
| `data/cattle_global/cattle_argentina.db` | 30 | 5 | 2 |
| `data/cattle_global/cattle_australia.db` | 21 | 7 | 2 |
| `data/cattle_global/cattle_brazil.db` | 19 | 6 | 2 |
| `data/cattle_global/cattle_canada.db` | 17 | 5 | 1 |
| `data/cattle_global/cattle_climate.db` | 43 | 14 | 5 |
| `data/cattle_global/cattle_comtrade.db` | 4 | 4 | 2 |
| `data/cattle_global/cattle_europe.db` | 21 | 10 | 5 |
| `data/cattle_global/cattle_fao.db` | 8 | 3 | 1 |
| `data/cattle_global/cattle_global.db` | 2 | 2 | 0 |
| `data/cattle_global/cattle_japan.db` | 7 | 7 | 0 |
| `data/cattle_global/cattle_korea.db` | 4 | 4 | 0 |
| `data/cattle_global/cattle_mexico.db` | 4 | 4 | 1 |
| `data/cattle_global/cattle_new_zealand.db` | 5 | 3 | 1 |
| `data/cattle_global/cattle_paraguay.db` | 4 | 4 | 0 |
| `data/cattle_global/cattle_uk.db` | 7 | 4 | 1 |
| `data/cattle_global/cattle_uruguay.db` | 29 | 4 | 1 |
| `data/cattle_global/cattle_usa.db` | 60 | 25 | 4 |
| `data/cattle_global_jobs.db` | 1 | 1 | 0 |
| `data/crawler/industry_news.db` | 23 | 16 | 7 |
| `data/crawler/beeftochina_prices.db` | 0 | 0 | 0 |
| `data/crawler/mooket_products.db` | 3 | 3 | 3 |
| `data/crawler/roujiaosuo_products.db` | 1 | 1 | 1 |
| `data/crawler/wechat_miniapp.db` | 3 | 3 | 0 |
| `data/crawler/wechat_oa.db` | 1 | 1 | 1 |
| `data/scheduler/scheduler.db` | 1 | 0 | 0 |

**按库的 `file:line` 明细**见附录 A（同表多建表点明细）。

## 2. G01a：代表性库深挖 —— `fetch_state`（多国采集 state 表）

### 2.1 哪些库有 `fetch_state` / `_fetch_state`

| 库                                         | 表                      |
| ------------------------------------------ | ----------------------- |
| `data/app/global_psd.db`                   | `_fetch_state`          |
| `data/cattle_global/_ibge_tmp.db`          | `_fetch_state`          |
| `data/cattle_global/cattle_argentina.db`   | `_fetch_state`          |
| `data/cattle_global/cattle_australia.db`   | `_fetch_state`          |
| `data/cattle_global/cattle_brazil.db`      | `_fetch_state`          |
| `data/cattle_global/cattle_canada.db`      | `_fetch_state`          |
| `data/cattle_global/cattle_climate.db`     | `_fetch_state`          |
| `data/cattle_global/cattle_comtrade.db`    | `_fetch_state`          |
| `data/cattle_global/cattle_europe.db`      | `_fetch_state`          |
| `data/cattle_global/cattle_fao.db`         | `_fetch_state`          |
| `data/cattle_global/cattle_global.db`      | `_fetch_state`          |
| `data/cattle_global/cattle_japan.db`       | `_fetch_state`          |
| `data/cattle_global/cattle_korea.db`       | `_fetch_state`          |
| `data/cattle_global/cattle_mexico.db`      | `_fetch_state`          |
| `data/cattle_global/cattle_new_zealand.db` | `_fetch_state`          |
| `data/cattle_global/cattle_paraguay.db`    | `_fetch_state`          |
| `data/cattle_global/cattle_uk.db`          | `_fetch_state`          |
| `data/cattle_global/cattle_uruguay.db`     | `_fetch_state`          |
| `data/cattle_global/cattle_usa.db`         | `_fetch_state`          |
| `data/cattle_global/_ibge_tmp.db`          | `fetch_state`           |
| `data/cattle_global/cattle_argentina.db`   | `fetch_state`           |
| `data/cattle_global/cattle_australia.db`   | `fetch_state`           |
| `data/cattle_global/cattle_brazil.db`      | `fetch_state`           |
| `data/cattle_global/cattle_canada.db`      | `fetch_state`           |
| `data/cattle_global/cattle_climate.db`     | `fetch_state`           |
| `data/cattle_global/cattle_comtrade.db`    | `fetch_state`           |
| `data/cattle_global/cattle_europe.db`      | `fetch_state`           |
| `data/cattle_global/cattle_fao.db`         | `fetch_state`           |
| `data/cattle_global/cattle_new_zealand.db` | `fetch_state`           |
| `data/cattle_global/cattle_uk.db`          | `fetch_state`           |
| `data/cattle_global/cattle_uruguay.db`     | `fetch_state`           |
| `data/cattle_global/cattle_usa.db`         | `fetch_state`           |
| `data/cattle_global/cattle_australia.db`   | `fetch_state_v1_backup` |
| `data/cattle_global/cattle_australia.db`   | `fetch_state_v2`        |

要点：存在**两套并行的 state 表**——

- `fetch_state`（键 = `source,dataset,slice_key`）：由 cattle_global adapter 建；**23 个 adapter 文件引用它，其中 21 份显式 `CREATE TABLE IF NOT EXISTS fetch_state`**（另 2 份 `brazil_cepea.py` / `canada_slaughter_adapter.py` 经共享 helper），共 14 个库持有该表；
- `_fetch_state`（键 = `source_name`，含 etag/last_modified）：由 `incremental_utils.py:56` **唯一一份** DDL 统一建，共 19 个库持有。

二者**不是同一张表的两份 DDL，而是两张不同的表**，收口时不能合并。 `cattle_australia.db` 另存 `fetch_state_v1_backup` / `fetch_state_v2`，是 ad-hoc 备份与 v2 演进形态。

### 2.2 `fetch_state` 全部建表点列集

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_ipcva.py:109` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py:372` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py:140` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_abs.py:63` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/b3_beef_stocks_adapter.py:253` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/brazil_secex.py:138` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/canada_adapter.py:175` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/climate_adapter.py:449` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py:660` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py:823` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_agri.py:145` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_comext.py:141` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_herds.py:61` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/fas_gats.py:160` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/grain_futures_adapter.py:110` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/new_zealand_adapter.py:115` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_pdsi_adapter.py:153` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_soil_moisture_adapter.py:88` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_weather_adapter.py:329` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/remaining_sources.py:117` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/uruguay_adapter.py:276` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/tests/test_base_collector.py:87` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:350` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:418` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:487` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/src/apps/crawler/cattle_global/tests/test_uruguay_adapter_fix.py:523` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/tests/apps/crawler/cattle_global/test_new_zealand_adapter.py:151` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/tests/test_schema_migration.py:6` | test | DYNAMIC |
| `backend/tests/test_schema_migration.py:313` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/tests/test_schema_migration.py:457` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:508` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:555` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:603` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:656` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_uruguay_annual_faena.py:111` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `scripts/collect_mag_full.py:180` | script | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `scripts/fetch_canada_comtrade.py:86` | script | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `scripts/fetch_comtrade_by_partner.py:407` | script | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `scripts/run_secex_collect.py:84` | script | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |

结论：**24 个生产 adapter 的 `fetch_state` 列集完全一致**（7 列 `source,dataset,slice_key,completed,row_count,updated_at,last_data_date`），与实库（如 `data/cattle_global/cattle_usa.db`）逐列相符。唯一的多形态来自 **测试代码**： `test_http_error_handling.py:350/418/487` 为 6 列（缺 `last_data_date`），属测试简化，不影响生产。 `australia_mla.py:355` 另建 `fetch_state_v2`（8 列，键改为 `source,report_id,from_date,to_date`），是**有意的 v2 升级**。

## 3. 同库同表多份建表语句的列集差异（G01b 问题 2 —— DDL 收口唯一真正障碍）

共 **14 张表**在代码内部存在 ≥2 种列集。逐条列出并给裁决：

### `ams_lmr_boxed_beef_cuts` （2 种列集；生产内部漂移=是）

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py:131` | source | (12c) ['id', 'report_date', 'report_slug', 'section_name', 'cut_description', 'quality_grade', 'price_dollars_per_cwt', 'price_range_low', 'price_range_high', 'number_trades', 'total_pounds', 'inserted_at'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py:166` | source | (13c) ['id', 'report_date', 'report_slug', 'section_name', 'section_slug', 'cut_description', 'quality_grade', 'price_dollars_per_cwt', 'price_range_low', 'price_range_high', 'number_trades', 'total_pounds', 'inserted_at'] |
| `backend/tests/test_ams_lmr_cuts.py:235` | test | (12c) ['id', 'report_date', 'report_slug', 'section_name', 'cut_description', 'quality_grade', 'price_dollars_per_cwt', 'price_range_low', 'price_range_high', 'number_trades', 'total_pounds', 'inserted_at'] |
| 实库 `data/cattle_global/cattle_usa.db` | LIVE | (13c) ['id', 'report_date', 'report_slug', 'section_name', 'section_slug', 'cut_description', 'quality_grade', 'price_dollars_per_cwt', 'price_range_low', 'price_range_high', 'number_trades', 'total_pounds', 'inserted_at'] |

### `articles` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/crawler/infrastructure/aafc_news_crawler.py:267` | source | (14c) ['id', 'title', 'url', 'source', 'category', 'summary', 'publish_time', 'crawl_time', 'product_type', 'created_at', 'is_junk', 'content', 'crawled_at', 'metadata'] |
| `backend/tests/services/test_beef_service.py:26` | test | (11c) ['id', 'title', 'url', 'source', 'category', 'summary', 'publish_time', 'crawl_time', 'product_type', 'created_at', 'is_junk'] |
| 实库 `data/app/article_management.db` | LIVE | (15c) ['id', 'title', 'content', 'summary', 'cover', 'category', 'tags', 'status', 'author', 'source', 'view_count', 'like_count', 'publish_time', 'created_at', 'updated_at'] |
| 实库 `data/app/beef.db` | LIVE | (14c) ['id', 'title', 'url', 'source', 'category', 'summary', 'publish_time', 'crawl_time', 'product_type', 'created_at', 'is_junk', 'content', 'crawled_at', 'metadata'] |
| 实库 `data/crawler/industry_news.db` | LIVE | (19c) ['id', 'title', 'url', 'url_hash', 'source', 'category', 'summary', 'publish_time', 'crawl_time', 'created_at', 'product_type', 'content', 'content_fetched_at', 'images_dir', 'pdf_urls', 'pdf_count', 'file_urls', 'file_info', 'is_junk'] |

### `fetch_state` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `scripts/collect_mag_full.py:180` | script | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `scripts/fetch_canada_comtrade.py:86` | script | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `scripts/fetch_comtrade_by_partner.py:407` | script | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `scripts/run_secex_collect.py:84` | script | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_ipcva.py:109` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py:372` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py:140` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_abs.py:63` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/b3_beef_stocks_adapter.py:253` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/brazil_secex.py:138` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/canada_adapter.py:175` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/climate_adapter.py:449` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py:660` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py:823` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_agri.py:145` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_comext.py:141` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_herds.py:61` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/fas_gats.py:160` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/grain_futures_adapter.py:110` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/new_zealand_adapter.py:115` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_pdsi_adapter.py:153` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_soil_moisture_adapter.py:88` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_weather_adapter.py:329` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/remaining_sources.py:117` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/uruguay_adapter.py:276` | source | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/tests/test_base_collector.py:87` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:350` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:418` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:487` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/src/apps/crawler/cattle_global/tests/test_uruguay_adapter_fix.py:523` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/tests/apps/crawler/cattle_global/test_new_zealand_adapter.py:151` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/tests/test_schema_migration.py:6` | test | DYNAMIC |
| `backend/tests/test_schema_migration.py:313` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| `backend/tests/test_schema_migration.py:457` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:508` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:555` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:603` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_schema_migration.py:656` | test | (6c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at'] |
| `backend/tests/test_uruguay_annual_faena.py:111` | test | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/_ibge_tmp.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_argentina.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_australia.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_brazil.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_canada.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_climate.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_comtrade.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_europe.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_fao.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_new_zealand.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_uk.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_uruguay.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |
| 实库 `data/cattle_global/cattle_usa.db` | LIVE | (7c) ['source', 'dataset', 'slice_key', 'completed', 'row_count', 'updated_at', 'last_data_date'] |

### `market_import_monthly` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/market_insight/infrastructure/data_sources/history_table_sync.py:46` | source | (12c) ['id', 'date', 'source', 'product_category', 'metric_name', 'caliber', 'trade_mode', 'region_name', 'region_scope', 'value', 'unit', 'field_name'] |
| `backend/tests/test_services_insight_boost.py:1418` | test | (11c) ['id', 'date', 'source', 'product_category', 'metric_name', 'caliber', 'region_name', 'region_scope', 'value', 'unit', 'field_name'] |
| 实库 `data/app/market_insight.db` | LIVE | (12c) ['id', 'date', 'source', 'product_category', 'metric_name', 'caliber', 'trade_mode', 'region_name', 'region_scope', 'value', 'unit', 'field_name'] |

### `mexico_slaughter` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/mexico_senasica.py:46` | source | (10c) ['id', 'date', 'state', 'species', 'category', 'head_count', 'carcass_weight_kg', 'unit', 'source', 'inserted_at'] |
| `backend/src/apps/crawler/cattle_global/infrastructure/adapters/mexico_siap_scraper.py:72` | source | (10c) ['id', 'date', 'state', 'species', 'category', 'head_count', 'carcass_weight_kg', 'unit', 'source', 'inserted_at'] |
| `backend/tests/test_faostat_source_isolation.py:26` | test | (9c) ['id', 'date', 'state', 'species', 'category', 'head_count', 'carcass_weight_kg', 'unit', 'inserted_at'] |
| `backend/tests/test_faostat_source_isolation.py:44` | test | (10c) ['id', 'date', 'state', 'species', 'category', 'head_count', 'carcass_weight_kg', 'unit', 'source', 'inserted_at'] |
| 实库 `data/cattle_global/cattle_mexico.db` | LIVE | (10c) ['id', 'date', 'state', 'species', 'category', 'head_count', 'carcass_weight_kg', 'unit', 'inserted_at', 'source'] |

### `monitor_change_records` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py:68` | source | (8c) ['id', 'source', 'enterprise_name', 'register_no', 'change_type', 'old_status', 'new_status', 'detected_at'] |
| `backend/tests/services/test_beef_service.py:109` | test | (5c) ['id', 'source', 'enterprise_name', 'register_no', 'status'] |
| 实库 `data/crawler/industry_news.db` | LIVE | (9c) ['id', 'source', 'enterprise_name', 'register_no', 'change_type', 'old_status', 'new_status', 'detected_at', 'change_details'] |

### `monitor_enterprises` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py:28` | source | (13c) ['id', 'source', 'enterprise_name', 'register_no', 'country', 'region', 'product_category', 'product_types', 'status', 'note', 'url', 'publish_time', 'crawl_time'] |
| `backend/tests/services/test_beef_service.py:77` | test | (9c) ['id', 'source', 'enterprise_name', 'country', 'product_category', 'product_types', 'status', 'register_no', 'note'] |
| 实库 `data/crawler/industry_news.db` | LIVE | (13c) ['id', 'source', 'enterprise_name', 'register_no', 'country', 'region', 'product_category', 'product_types', 'status', 'note', 'url', 'publish_time', 'crawl_time'] |

### `monitor_schedule_config` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py:82` | source | (11c) ['id', 'enabled', 'interval_hours', 'cifer_interval_hours', 'meat_interval_hours', 'suspended_interval_hours', 'cifer_enabled', 'meat_enabled', 'suspended_enabled', 'cifer_categories', 'updated_at'] |
| `backend/tests/services/test_beef_service.py:92` | test | (11c) ['id', 'enabled', 'interval_hours', 'cifer_enabled', 'cifer_interval_hours', 'meat_enabled', 'meat_interval_hours', 'suspended_enabled', 'suspended_interval_hours', 'cifer_categories', 'updated_at'] |
| 实库 `data/crawler/industry_news.db` | LIVE | (11c) ['id', 'enabled', 'interval_hours', 'updated_at', 'cifer_interval_hours', 'meat_interval_hours', 'suspended_interval_hours', 'cifer_enabled', 'meat_enabled', 'suspended_enabled', 'cifer_categories'] |

### `mooket_macro_data` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `scripts/migration/migrate_to_unified_prices.py:62` | script | (12c) ['id', 'factor_name', 'category_path', 'product_category', 'date', 'metric_value', 'unit', 'price_type', 'change_value', 'change_ratio', 'created_at', 'updated_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/mooket/mooket_macro_data.py:338` | source | (19c) ['id', 'factor_id', 'factor_name', 'category_path', 'product_category', 'origin', 'feeding_mode', 'product_name', 'date', 'metric_value', 'unit', 'price_type', 'compare_date', 'change_value', 'change_ratio', 'source', 'raw_json', 'created_at', 'updated_at'] |
| 实库 `data/app/market_prices.db` | LIVE | (23c) ['id', 'factor_name', 'category_path', 'product_category', 'date', 'metric_value', 'unit', 'price_type', 'change_value', 'change_ratio', 'created_at', 'updated_at', 'source', 'factor_id', 'origin', 'feeding_mode', 'product_name', 'compare_date', 'raw_json', 'sku_code', 'factory_code', 'spot_price', 'supply_type'] |
| 实库 `data/crawler/mooket_products.db` | LIVE | (23c) ['id', 'factor_id', 'factor_name', 'category_path', 'product_category', 'origin', 'feeding_mode', 'product_name', 'date', 'metric_value', 'unit', 'price_type', 'compare_date', 'change_value', 'change_ratio', 'source', 'raw_json', 'created_at', 'updated_at', 'sku_code', 'factory_code', 'spot_price', 'supply_type'] |

### `prices` （4 种列集；生产内部漂移=是）

| file:line | 层 | 列集 |
| --- | --- | --- |
| `scripts/migration/migrate_to_unified_prices.py:40` | script | (13c) ['id', 'sku_code', 'factory_code', 'date', 'supply_type', 'price_type', 'price', 'change_value', 'change_ratio', 'compare_date', 'currency_type', 'grade', 'created_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/beeftochina/crawler.py:164` | source | (13c) ['id', 'sku_code', 'factory_code', 'date', 'supply_type', 'price_type', 'price', 'change_value', 'change_ratio', 'compare_date', 'currency_type', 'grade', 'created_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/mooket/mooket_db.py:131` | source | (13c) ['id', 'sku_code', 'factory_code', 'date', 'supply_type', 'price_type', 'price', 'change_value', 'change_ratio', 'compare_date', 'currency_type', 'grade', 'created_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py:800` | source | (13c) ['id', 'sku_code', 'factory_code', 'date', 'supply_type', 'price_type', 'price', 'currency_type', 'grade', 'spec', 'warehouse', 'quantity', 'created_at'] |
| `backend/src/apps/crawler/api/controllers_wechat_prices.py:50` | source | (12c) ['id', 'sku_code', 'factory_code', 'date', 'supply_type', 'price_type', 'price', 'currency_type', 'grade', 'spec', 'warehouse', 'quantity'] |
| `backend/tests/test_routers_base_data.py:107` | test | (4c) ['id', 'product_name', 'price', 'is_active'] |
| 实库 `data/app/market_prices.db` | LIVE | (16c) ['id', 'sku_code', 'factory_code', 'date', 'supply_type', 'price_type', 'price', 'change_value', 'change_ratio', 'compare_date', 'currency_type', 'grade', 'created_at', 'spec', 'warehouse', 'quantity'] |
| 实库 `data/crawler/mooket_products.db` | LIVE | (11c) ['id', 'sku_code', 'factory_code', 'date', 'price_type', 'spot_price', 'change_value', 'change_ratio', 'compare_date', 'created_at', 'updated_at'] |

### `products` （3 种列集；生产内部漂移=是）

| file:line | 层 | 列集 |
| --- | --- | --- |
| `scripts/migration/migrate_to_unified_prices.py:22` | script | (9c) ['id', 'sku_code', 'data_source', 'product_category', 'origin', 'feeding_mode', 'product_name', 'created_at', 'updated_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/beeftochina/crawler.py:151` | source | (9c) ['id', 'sku_code', 'data_source', 'product_category', 'origin', 'feeding_mode', 'product_name', 'created_at', 'updated_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/mooket/mooket_db.py:97` | source | (9c) ['id', 'sku_code', 'data_source', 'product_category', 'origin', 'feeding_mode', 'product_name', 'created_at', 'updated_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py:772` | source | (9c) ['id', 'sku_code', 'data_source', 'product_category', 'origin', 'feeding_mode', 'product_name', 'created_at', 'updated_at'] |
| `backend/src/apps/business_crawler/infrastructure/crawlers/roujiaosuo/crawler.py:431` | source | (16c) ['id', '厂号', '产品名称', '产品分类', '供货类型', '产地', '价格', '价格单位', '价格_元_吨', '数量', '数量单位', '数量_吨', '仓库', '更新时间', '链接', '爬取时间'] |
| `backend/src/apps/crawler/api/controllers_wechat_prices.py:35` | source | (9c) ['id', 'sku_code', 'data_source', 'product_category', 'origin', 'feeding_mode', 'product_name', 'created_at', 'updated_at'] |
| `backend/tests/test_repositories_product.py:141` | test | (16c) ['id', '厂号', '产品名称', '产品分类', '供货类型', '产地', '价格', '价格单位', '价格_元_吨', '数量', '数量单位', '数量_吨', '仓库', '更新时间', '链接', '爬取时间'] |
| `backend/tests/test_repositories_product.py:312` | test | (16c) ['id', '厂号', '产品名称', '产品分类', '供货类型', '产地', '价格', '价格单位', '价格_元_吨', '数量', '数量单位', '数量_吨', '仓库', '更新时间', '链接', '爬取时间'] |
| `backend/tests/test_repositories_product.py:516` | test | (16c) ['id', '厂号', '产品名称', '产品分类', '供货类型', '产地', '价格', '价格单位', '价格_元_吨', '数量', '数量单位', '数量_吨', '仓库', '更新时间', '链接', '爬取时间'] |
| `backend/tests/test_repositories_product.py:642` | test | (16c) ['id', '厂号', '产品名称', '产品分类', '供货类型', '产地', '价格', '价格单位', '价格_元_吨', '数量', '数量单位', '数量_吨', '仓库', '更新时间', '链接', '爬取时间'] |
| `backend/tests/test_routers_base_data.py:92` | test | (6c) ['id', 'product_name', 'vat_rate', 'product_type', 'meat_type', 'is_active'] |
| 实库 `data/app/base_data.db` | LIVE | (8c) ['id', 'product_name', 'vat_rate', 'product_type', 'meat_type', 'is_active', 'created_at', 'updated_at'] |
| 实库 `data/app/market_prices.db` | LIVE | (9c) ['id', 'sku_code', 'data_source', 'product_category', 'origin', 'feeding_mode', 'product_name', 'created_at', 'updated_at'] |
| 实库 `data/crawler/mooket_products.db` | LIVE | (8c) ['id', 'sku_code', 'origin', 'feeding_mode', 'product_name', 'created_at', 'updated_at', 'product_category'] |
| 实库 `data/crawler/roujiaosuo_products.db` | LIVE | (19c) ['id', '厂号', '产品名称', '产品分类', '供货类型', '产地', '价格', '价格单位', '价格_元_吨', '数量', '数量单位', '数量_吨', '仓库', '更新时间', '链接', '爬取时间', '单位是否修正', '原始单位', '修正后单位'] |

### `shipping_routes` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/crawler/cattle_global/shipping/tests/conftest.py:42` | test | (6c) ['id', 'route_code', 'route_name', 'route_type', 'source_name', 'created_at'] |
| `backend/src/apps/crawler/cattle_global/shipping/tests/test_excel_upload_isolation.py:21` | test | (10c) ['id', 'route_code', 'route_name', 'source', 'origin_region', 'origin_countries', 'destination', 'unit', 'created_at', 'updated_at'] |
| 实库 `data/app/backups/unified_backup_before_biz_req_no_20260912.db` | LIVE | (10c) ['id', 'route_code', 'route_name', 'source', 'origin_region', 'origin_countries', 'destination', 'unit', 'created_at', 'updated_at'] |
| 实库 `data/app/shipping_freight.db` | LIVE | (10c) ['id', 'route_code', 'route_name', 'source', 'origin_region', 'origin_countries', 'destination', 'unit', 'created_at', 'updated_at'] |
| 实库 `data/app/unified.db` | LIVE | (10c) ['id', 'route_code', 'route_name', 'source', 'origin_region', 'origin_countries', 'destination', 'unit', 'created_at', 'updated_at'] |

### `test_clean_table` （2 种列集；生产内部漂移=否（仅测试/脚本））

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/crawler/cattle_global/tests/test_fetch_failure_no_clear.py:404` | test | (4c) ['k', 'value', 'date', 'source'] |
| `backend/src/apps/crawler/cattle_global/tests/test_fetch_failure_no_clear.py:412` | test | (3c) ['k', 'value', 'date'] |
| 实库 | — | （该表名不在任何实库） |

### `wechat_oa_prices` （2 种列集；生产内部漂移=是）

| file:line | 层 | 列集 |
| --- | --- | --- |
| `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py:840` | source | (24c) ['id', 'source_miniapp', 'product_name', 'product_category', 'origin', 'part', 'price', 'price_min', 'price_max', 'price_unit', 'price_type', 'quantity', 'quantity_unit', 'published_date', 'article_url', 'article_title', 'raw_data', 'feeding_mode', 'spec', 'warehouse', 'brand', 'remark', 'created_at', 'currency'] |
| `backend/src/apps/crawler/api/controllers_wechat_oa_prices.py:37` | source | (24c) ['id', 'source_miniapp', 'product_name', 'product_category', 'origin', 'part', 'price', 'price_min', 'price_max', 'price_unit', 'price_type', 'quantity', 'quantity_unit', 'published_date', 'article_url', 'article_title', 'raw_data', 'feeding_mode', 'spec', 'warehouse', 'brand', 'remark', 'currency', 'created_at'] |
| 实库 `data/crawler/wechat_oa.db` | LIVE | (24c) ['id', 'source_miniapp', 'product_name', 'product_category', 'origin', 'part', 'price', 'price_min', 'price_max', 'price_unit', 'price_type', 'quantity', 'quantity_unit', 'published_date', 'article_url', 'article_title', 'raw_data', 'feeding_mode', 'spec', 'warehouse', 'brand', 'remark', 'created_at', 'currency'] |

### 3.1 裁决（哪一份是「对的」）

裁决原则：**以实库（真相源，ADR-034）为准**；当实库与任何代码 DDL 都不一致时，说明实库被「列迁移脚本 / 运行时动态 DDL」改过，需单独确认。逐条：

| 表 | 谁先执行（谁定 schema） | 实库事实 | 裁决 |
| --- | --- | --- | --- |
| `fetch_state` | 首个被调用的 adapter 的 DDL（21 份显式建表、列集完全相同） | 与代码 7 列逐列一致 | ✅ **无漂移**：21 份等价，保留任一份即可。测试的 6 列变体（`test_http_error_handling.py`）不必对齐 |
| `fetch_state_v2` | `australia_mla.py:355`（唯一建表点） | `cattle_australia.db` 有 v1/v2 双表 | ✅ 有意的 v1→v2 演进，非漂移；收口时按「同表演进」纳入迁移历史 |
| `operation_logs` | `core/logs.py` 在 **import 时**先执行 → 定 schema | `logs.db` 23 列 | ✅ **已收敛**（ADR-034/036）：`logs.py:247` 与 `logs_repository.py:132` 现完全一致（23 列），有契约测试锁死 |
| `ams_lmr_boxed_beef_cuts` | `usda_ams_lmr.py:131`（V1,12c）先执行 → 定 schema；`:166`（V2,13c）后执行静默空操作 | 见上方实库形状 | ⚠️ **V1 先跑定 schema**，V2 靠 `_migrate_cuts_dimension` 在线补列。实库若已含 `section_slug` 则 V2 为期望态 → 已 ALLOWLIST，迁移动到时保留两段 |
| `products` | 各库各自先跑（同名不同库） | `base_data`(8c)/`market_prices`(9c)/`mooket_products`(8c)/`roujiaosuo`(19c, 中文列) | ❌ **同名表跨库多形态**：非「漂移」，是**按库拆表**。裁决=各库保留各自形状，迁移按库建表 |
| `prices` | 同上 | `market_prices`(16c)/`mooket_products`(11c) | ❌ 同上，按库拆表 |
| `articles` | 同上 | `article_management`(15c)/`beef`(14c)/`beef_cattle_articles`(19c) | ❌ 同上，且 `beef_cattle_articles` 含 FTS 影子表，需单独处理 |
| `mooket_macro_data` | `mooket_macro_data.py:338`（19c）先跑；`migrate_to_unified_prices.py:62`（12c）为历史脚本 | `market_prices`/`mooket_products` 均 **23c** | ❌ **实库 23 列 ≠ 任何代码 DDL（19/12）**：实库被列迁移加过 4 列（`sku_code,factory_code,spot_price,supply_type`）。裁决=**以实库 23 列为准**，两份代码 DDL 都过时，需修正 |
| `wechat_oa_prices` | `niuxiaohao/crawler.py:840` 与 `controllers_wechat_oa_prices.py:37` | `wechat_oa.db` 24c | ⚠️ **仅列序差异**（集合相同）。裁决=集合一致、无数据风险，收口时统一列序 |
| `market_import_monthly` | `history_table_sync.py:46`（source,12c） | `market_insight.db` 12c | ✅ source 与实库一致；差异项（11c）来自测试，不必对齐 |
| `monitor_enterprises` | `monitor_db.py:28`（13c） | `industry_news.db` 13c | ✅ source 与实库一致；差异项来自测试桩 |
| `monitor_change_records` | `monitor_db.py:68`（8c） | `industry_news.db` **9c**（多 `change_details`） | ⚠️ **source 过时**：实库多 1 列，裁决=以实库为准，补齐 `change_details` 到 DDL |
| `monitor_schedule_config` | `monitor_db.py:82`（11c） | `industry_news.db` 11c | ⚠️ 仅列序差异，集合一致，无数据风险 |

> **必须先裁决才能迁移**：上表中标 ❌ 的 4 张跨库同名表（`products`/`prices`/`articles`/`mooket_macro_data`）——需先定「按库建表」策略；标 ⚠️ 的 `ams_lmr_boxed_beef_cuts` 与 `wechat_oa_prices` 需确认形态后统一。

## 4. 两向差集（G01b 问题 3）

### 4.1 代码有表、实库全无（source 侧）

共 4 张：`agridata_taxud_import`, `iam_fields`, `japan_imports`, `wasde_data_v2`

| 表 | 建表点 | 说明 |
| --- | --- | --- |
| `agridata_taxud_import` | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py:788` | 该表名不在任何非空库中，可能：从未在本机初始化 / 目标库是运行期才建 |
| `iam_fields` | `backend/src/apps/iam/infrastructure/repositories.py:742` | 该表名不在任何非空库中，可能：从未在本机初始化 / 目标库是运行期才建 |
| `japan_imports` | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/japan_maff.py:36` | 该表名不在任何非空库中，可能：从未在本机初始化 / 目标库是运行期才建 |
| `wasde_data_v2` | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/wasde_collector.py:195` | 该表名不在任何非空库中，可能：从未在本机初始化 / 目标库是运行期才建 |

> 含 test/script 的完整差集共 10 张：`agridata_taxud_import`, `iam_fields`, `japan_imports`, `mexico_inventory`, `quant_strategy`, `t`, `test`, `test_clean_table`, `test_data`, `wasde_data_v2`。

### 4.2 实库有表、代码无建表点（反向 —— 运行时动态建表 / 历史遗留）

共 **241 张**。这意味着这些表**不是由任何 `CREATE TABLE` 字面量建的**，而是：(a) pandas `DataFrame.to_sql()` / 动态拼 DDL（多国采集的 `ipea_*`、`ibge_*`、`faao_*` 等）；(b) Alembic 迁移建的（`unified.db` 有 `alembic_version`=fc60ce8cc6b0，整库由 ORM 管理）；(c) 历史遗留 / 手工建表。

以下按「出现库数」排名前列（完整清单见附录 B）：

| 出现库数 | 表名 | 代表库 |
| --- | --- | --- |
| 3 | `shipping_crawl_logs` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `alembic_version` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `b3_bgi_futures` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `backtest_history` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `crawl_log` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `factor_analysis_results` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `factor_definitions` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `forecast_reconciliation` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `generated_table` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `ibge_slaughter_monthly` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ibge_slaughter_state` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abpebo12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abpebv12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abpeno12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abpeva12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abqubo12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abqubv12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abquno12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_abate12_abquva12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_deral12_prbgo12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `ipea_ifs12_beefb12` | `data/cattle_global/_ibge_tmp.db` |
| 2 | `llm_prompt_templates` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `llm_providers` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `llm_usage_logs` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `macro_source_data` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `market_insight_audit_logs` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `market_insight_forecast_versions` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `minerva_price_index` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `profit_records` | `data/app/logs.db` |
| 2 | `quant_alert_channel_settings` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_alert_events` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_backtest_comparisons` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_backtest_orders` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_backtest_positions` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_backtests` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_exchange_account` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_experiment` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_experiment_result` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_notification_config` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_paper_orders` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_paper_positions` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_signal_log` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_strategies` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_strategy_notification` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_strategy_positions` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_strategy_trades` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_strategy_versions` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_workflow` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_workflow_log` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_workflow_node_output` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `quant_workflow_run` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `sktime_bias_reviews` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `sktime_impulse_scenarios` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `sktime_model_records` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `sktime_prediction_records` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `sktime_templates` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 2 | `sktime_versions` | `data/app/backups/unified_backup_before_biz_req_no_20260912.db` |
| 1 | `_meta_crawl` | `data/cattle_global/cattle_argentina.db` |
| 1 | `_meta_table_info` | `data/cattle_global/cattle_argentina.db` |
| 1 | `_meta_translation` | `data/cattle_global/cattle_argentina.db` |

## 5. DDL 执行时机分布（G01b 问题 4 —— 决定 G02 批次怎么切）

| 时机 | 入口 `file:line` | 机制 | 证据 |
| --- | --- | --- | --- |
| **import 时（最隐蔽）** | `backend/src/shared/core/logs.py:966` | 模块顶层直接 `init_database()` | 任何 `import ...core.logs` 即建 `system_monitor_logs`/`api_access_logs`/`operation_logs`/`login_logs`/`error_logs` |
| **startup（FastAPI lifespan）** | `backend/src/bootstrap/lifespan.py:49` → `init_all_databases()` | 进程启动 | 串起 `init_orm_db`(`init_db`)、`init_logs_db`、`init_dict_db`、`init_break_even_db`、`_init_industry_database`(`beef_db.init_db`) |
| **startup 子项** | `backend/src/bootstrap/db_init.py:11,30,31,32,45` | 启动批 | logs/dict/break_even/beef 四库 |
| **lazy-init（首次使用）** | `backend/src/shared/repositories/logs_repository.py:113` `init_db()`；`backend/src/apps/*/infrastructure/repositories.py` | 仓储/服务首次实例化 | `operation_logs`/`system_logs`/`login_logs`/`online_users` |
| **crawler 首采** | 23 个 adapter 文件引用 `fetch_state`（其中 21 份显式建表，如 `.../adapters/argentina_ipcva.py:109`；`brazil_cepea.py`/`canada_slaughter_adapter.py` 经共享 helper） | 采集任务触发 | 无显式启动注册，随采集运行 |
| **迁移/一次性脚本** | `backend/src/apps/crawler/cattle_global/scripts/migrate_crawl_log_columns.py`、`scripts/migration/migrate_to_unified_prices.py`、`scripts/init_wechat_miniapp_db.py`、`scripts/_migrate_db.py` | 人工执行 | 手工跑 |

**切批含义**：startup 批（lifespan 串起的 5 库）可整体先迁；import 时建表（logs 系列）风险最高——会被任何进程在**无迁移框架**的情况下抢先执行；crawler 首采批最分散。

## 6. go/no-go 判据（G01b 问题 5）

### 结论：**有条件 go** —— 建议按库切 **3 批**，`migrations/` 骨架优先覆盖 startup 批。

| 批次 | 范围 | 依据 | 危险度 |
| --- | --- | --- | --- |
| **第 1 批** | `data/app/*`（logs/unified/iam/base*data/market*\* 等 14 库，startup + lazy-init 建表） | 建表点集中在少数仓储/服务文件；`unified.db` 已是 Alembic 库，纳入同一框架最自然 | 中 |
| **第 2 批** | `data/crawler/*` + `data/scheduler/*` + `cattle_global_jobs.db` | 站点库同名表（`products`/`prices` 在 4 库形状不同）需先按库裁决 | 中 |
| **第 3 批（最危险）** | `data/cattle_global/*`（16 国别库 + `_ibge_tmp`） | 24 adapter 各带 DDL；大量运行时动态建表（`ipea_*`/`ibge_*`/`faao_*`，见 §4.2）；`fetch_state` 虽一致但 `fetch_state_v2` 等演进形态并存 | **高** |

**必须先裁决才能迁移**的条数（阻塞项）：

1. 同名表跨库多形态（`products`/`prices`/`articles`/`mooket_macro_data`）—— 需定「按库建表」策略；
2. 运行时动态建表 **241 张** —— 迁移框架管不到，需白名单冻结或逐个改造；
3. `fetch_state_v2` 等「同表演进形态」—— 需确认 v1→v2 迁移是否已在实库完成。

**放弃条件（沿用 roadmap）**：若盘出漂移 >20 处且裁决失控 → 降级为「只收敛新表，存量带 `expires` 白名单冻结」。当前代码内漂移表 **14 张**，其中**生产内部漂移 4 张** —— 未触及 20 的放弃阈值。

## 7. 未能证实 / 置信度声明

- **库→建表点映射**为启发式（显式 `.db` 字面量 + adapter 国别命名）。cattle_global adapter 运行时按国家参数化，故 §1.2 对国别库的 `file:line` 归属存在不确定性；表级漂移裁决（§3）以实库形状为准，不受此影响。
- 跳过库：`data/app/cattle_korea.db` —— 0 字节。
- 跳过库：`data/app/cattle_paraguay.db` —— 0 字节。
- 跳过库：`data/app/data_sources.db` —— 0 字节。
- 跳过库：`data/cattle_fao.db` —— 0 字节。
- 跳过库：`data/cattle_global/cattle_japan_estat.db` —— 0 字节。
- 跳过库：`data/cattle_global/unified.db` —— 0 字节。
- 跳过库：`data/cattle_mexico.db` —— 0 字节。
- 跳过库：`data/cattle_paraguay.db` —— 0 字节。
- 动态拼接 DDL 10 处无法静态解析列集，未纳入漂移计数（避免假阳性），已在 §4.2 以「代码无建表点」侧面体现。

---

## 附录 A：同表多建表点 file:line 明细

| 表 | 建表点数 | 层 | file:line | 列集 |
| --- | --- | --- | --- | --- |
| `agridata_beef_prices` | 2 | script | `scripts/agridata_init_v2.py:92` | (12c) |
| `agridata_beef_prices` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py:685` | (12c) |
| `agridata_cereal_prices` | 2 | script | `scripts/agridata_init_v2.py:144` | (13c) |
| `agridata_cereal_prices` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py:706` | (13c) |
| `agridata_dairy_prices` | 2 | source | `backend/src/apps/crawler/cattle_global/api/agridata_extra.py:52` | (10c) |
| `agridata_dairy_prices` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py:758` | (10c) |
| `agridata_raw_milk_prices` | 2 | source | `backend/src/apps/crawler/cattle_global/api/agridata_extra.py:67` | (10c) |
| `agridata_raw_milk_prices` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py:773` | (10c) |
| `ams_lmr_boxed_beef_cuts` | 3 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py:131` | (12c) |
| `ams_lmr_boxed_beef_cuts` | 3 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py:166` | (13c) |
| `ams_lmr_boxed_beef_cuts` | 3 | test | `backend/tests/test_ams_lmr_cuts.py:235` | (12c) |
| `articles` | 2 | source | `backend/src/apps/crawler/infrastructure/aafc_news_crawler.py:267` | (14c) |
| `articles` | 2 | test | `backend/tests/services/test_beef_service.py:26` | (11c) |
| `cftc_cot` | 2 | source | `backend/src/apps/crawler/cattle_global/api/climate_extra.py:75` | (19c) |
| `cftc_cot` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/cftc_cot_adapter.py:91` | (19c) |
| `comtrade_trade_by_partner` | 3 | script | `scripts/fetch_canada_comtrade_by_partner.py:350` | (14c) |
| `comtrade_trade_by_partner` | 3 | script | `scripts/fetch_comtrade_by_partner.py:388` | (14c) |
| `comtrade_trade_by_partner` | 3 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py:840` | (14c) |
| `crawl_logs` | 2 | source | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/system_db.py:103` | (6c) |
| `crawl_logs` | 2 | test | `backend/tests/services/test_beef_service.py:65` | (6c) |
| `crawl_progress` | 2 | source | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/system_db.py:124` | (8c) |
| `crawl_progress` | 2 | test | `backend/tests/services/test_beef_service.py:51` | (8c) |
| `fetch_state` | 39 | script | `scripts/collect_mag_full.py:180` | (7c) |
| `fetch_state` | 39 | script | `scripts/fetch_canada_comtrade.py:86` | (6c) |
| `fetch_state` | 39 | script | `scripts/fetch_comtrade_by_partner.py:407` | (6c) |
| `fetch_state` | 39 | script | `scripts/run_secex_collect.py:84` | (6c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_ipcva.py:109` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py:372` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py:140` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_abs.py:63` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/b3_beef_stocks_adapter.py:253` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/brazil_secex.py:138` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/canada_adapter.py:175` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/climate_adapter.py:449` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py:660` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/comtrade_adapter.py:823` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_agri.py:145` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_comext.py:141` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_herds.py:61` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/fas_gats.py:160` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/grain_futures_adapter.py:110` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/new_zealand_adapter.py:115` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_pdsi_adapter.py:153` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_soil_moisture_adapter.py:88` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_weather_adapter.py:329` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/remaining_sources.py:117` | (7c) |
| `fetch_state` | 39 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/uruguay_adapter.py:276` | (7c) |
| `fetch_state` | 39 | test | `backend/src/apps/crawler/cattle_global/tests/test_base_collector.py:87` | (7c) |
| `fetch_state` | 39 | test | `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:350` | (6c) |
| `fetch_state` | 39 | test | `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:418` | (6c) |
| `fetch_state` | 39 | test | `backend/src/apps/crawler/cattle_global/tests/test_http_error_handling.py:487` | (6c) |
| `fetch_state` | 39 | test | `backend/src/apps/crawler/cattle_global/tests/test_uruguay_adapter_fix.py:523` | (7c) |
| `fetch_state` | 39 | test | `backend/tests/apps/crawler/cattle_global/test_new_zealand_adapter.py:151` | (7c) |
| `fetch_state` | 39 | test | `backend/tests/test_schema_migration.py:6` | DYNAMIC |
| `fetch_state` | 39 | test | `backend/tests/test_schema_migration.py:313` | (7c) |
| `fetch_state` | 39 | test | `backend/tests/test_schema_migration.py:457` | (6c) |
| `fetch_state` | 39 | test | `backend/tests/test_schema_migration.py:508` | (6c) |
| `fetch_state` | 39 | test | `backend/tests/test_schema_migration.py:555` | (6c) |
| `fetch_state` | 39 | test | `backend/tests/test_schema_migration.py:603` | (6c) |
| `fetch_state` | 39 | test | `backend/tests/test_schema_migration.py:656` | (6c) |
| `fetch_state` | 39 | test | `backend/tests/test_uruguay_annual_faena.py:111` | (7c) |
| `fetch_state_v2` | 4 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_mla.py:355` | (8c) |
| `fetch_state_v2` | 4 | test | `backend/tests/test_schema_migration.py:350` | (8c) |
| `fetch_state_v2` | 4 | test | `backend/tests/test_schema_migration.py:402` | (8c) |
| `fetch_state_v2` | 4 | test | `backend/tests/test_schema_migration.py:666` | (8c) |
| `iam_field_perms` | 2 | source | `backend/src/apps/iam/infrastructure/repositories.py:532` | (8c) |
| `iam_field_perms` | 2 | test | `backend/tests/test_iam_field_perm.py:91` | (8c) |
| `log_dict` | 2 | script | `backend/scripts/rebuild_api_access_logs.py:240` | (3c) |
| `log_dict` | 2 | source | `backend/src/shared/core/logs.py:102` | (3c) |
| `login_logs` | 2 | source | `backend/src/shared/core/logs.py:276` | (8c) |
| `login_logs` | 2 | source | `backend/src/shared/repositories/logs_repository.py:177` | (8c) |
| `mag_meta` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py:83` | (2c) |
| `mag_meta` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py:383` | (2c) |
| `market_import_monthly` | 2 | source | `backend/src/apps/market_insight/infrastructure/data_sources/history_table_sync.py:46` | (12c) |
| `market_import_monthly` | 2 | test | `backend/tests/test_services_insight_boost.py:1418` | (11c) |
| `mexico_inventory` | 2 | test | `backend/tests/test_faostat_source_isolation.py:63` | (5c) |
| `mexico_inventory` | 2 | test | `backend/tests/test_faostat_source_isolation.py:177` | (5c) |
| `mexico_slaughter` | 4 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/mexico_senasica.py:46` | (10c) |
| `mexico_slaughter` | 4 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/mexico_siap_scraper.py:72` | (10c) |
| `mexico_slaughter` | 4 | test | `backend/tests/test_faostat_source_isolation.py:26` | (9c) |
| `mexico_slaughter` | 4 | test | `backend/tests/test_faostat_source_isolation.py:44` | (10c) |
| `monitor_change_records` | 2 | source | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py:68` | (8c) |
| `monitor_change_records` | 2 | test | `backend/tests/services/test_beef_service.py:109` | (5c) |
| `monitor_enterprises` | 2 | source | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py:28` | (13c) |
| `monitor_enterprises` | 2 | test | `backend/tests/services/test_beef_service.py:77` | (9c) |
| `monitor_metrics` | 3 | source | `backend/src/apps/monitor/infrastructure/repositories.py:239` | (5c) |
| `monitor_metrics` | 3 | source | `backend/src/apps/monitor/infrastructure/repositories.py:260` | (5c) |
| `monitor_metrics` | 3 | test | `backend/tests/test_monitor_application.py:32` | (5c) |
| `monitor_progress` | 2 | source | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py:49` | (14c) |
| `monitor_progress` | 2 | source | `backend/src/bootstrap/scheduler_init.py:111` | (14c) |
| `monitor_schedule_config` | 2 | source | `backend/src/apps/industry_news_crawler/infrastructure/persistence/db_modules/monitor_db.py:82` | (11c) |
| `monitor_schedule_config` | 2 | test | `backend/tests/services/test_beef_service.py:92` | (11c) |
| `mooket_macro_data` | 2 | script | `scripts/migration/migrate_to_unified_prices.py:62` | (12c) |
| `mooket_macro_data` | 2 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/mooket/mooket_macro_data.py:338` | (19c) |
| `nass_crop_progress` | 2 | source | `backend/src/apps/crawler/cattle_global/api/climate_extra.py:99` | (8c) |
| `nass_crop_progress` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/nass_pasture_crop_adapter.py:123` | (8c) |
| `operation_logs` | 2 | source | `backend/src/shared/core/logs.py:247` | (23c) |
| `operation_logs` | 2 | source | `backend/src/shared/repositories/logs_repository.py:132` | (23c) |
| `pasture_soil_moisture` | 2 | source | `backend/src/apps/crawler/cattle_global/api/climate_extra.py:135` | (7c) |
| `pasture_soil_moisture` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_soil_moisture_adapter.py:76` | (7c) |
| `pasture_spei` | 2 | source | `backend/src/apps/crawler/cattle_global/api/climate_extra.py:123` | (7c) |
| `pasture_spei` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_spei_adapter.py:67` | (7c) |
| `prices` | 6 | script | `scripts/migration/migrate_to_unified_prices.py:40` | (13c) |
| `prices` | 6 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/beeftochina/crawler.py:164` | (13c) |
| `prices` | 6 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/mooket/mooket_db.py:131` | (13c) |
| `prices` | 6 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py:800` | (13c) |
| `prices` | 6 | source | `backend/src/apps/crawler/api/controllers_wechat_prices.py:50` | (12c) |
| `prices` | 6 | test | `backend/tests/test_routers_base_data.py:107` | (4c) |
| `products` | 11 | script | `scripts/migration/migrate_to_unified_prices.py:22` | (9c) |
| `products` | 11 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/beeftochina/crawler.py:151` | (9c) |
| `products` | 11 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/mooket/mooket_db.py:97` | (9c) |
| `products` | 11 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py:772` | (9c) |
| `products` | 11 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/roujiaosuo/crawler.py:431` | (16c) |
| `products` | 11 | source | `backend/src/apps/crawler/api/controllers_wechat_prices.py:35` | (9c) |
| `products` | 11 | test | `backend/tests/test_repositories_product.py:141` | (16c) |
| `products` | 11 | test | `backend/tests/test_repositories_product.py:312` | (16c) |
| `products` | 11 | test | `backend/tests/test_repositories_product.py:516` | (16c) |
| `products` | 11 | test | `backend/tests/test_repositories_product.py:642` | (16c) |
| `products` | 11 | test | `backend/tests/test_routers_base_data.py:92` | (6c) |
| `secex_trade` | 2 | script | `scripts/run_secex_collect.py:92` | (17c) |
| `secex_trade` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/brazil_secex.py:156` | (17c) |
| `shipping_prices` | 2 | test | `backend/src/apps/crawler/cattle_global/shipping/tests/conftest.py:54` | (7c) |
| `shipping_prices` | 2 | test | `backend/src/apps/crawler/cattle_global/shipping/tests/test_excel_upload_isolation.py:37` | (7c) |
| `shipping_routes` | 2 | test | `backend/src/apps/crawler/cattle_global/shipping/tests/conftest.py:42` | (6c) |
| `shipping_routes` | 2 | test | `backend/src/apps/crawler/cattle_global/shipping/tests/test_excel_upload_isolation.py:21` | (10c) |
| `t` | 5 | test | `backend/src/apps/crawler/cattle_global/tests/test_uruguay_adapter_fix.py:100` | DYNAMIC |
| `t` | 5 | test | `backend/src/apps/crawler/cattle_global/tests/test_whitelist_auto_expire.py:86` | DYNAMIC |
| `t` | 5 | test | `backend/tests/test_core_helpers.py:149` | DYNAMIC |
| `t` | 5 | test | `backend/tests/test_core_modules_boost.py:138` | DYNAMIC |
| `t` | 5 | test | `backend/tests/test_helpers.py:157` | DYNAMIC |
| `test` | 3 | test | `backend/tests/test_code_generator.py:664` | (1c) |
| `test` | 3 | test | `backend/tests/test_code_generator.py:1104` | (1c) |
| `test` | 3 | test | `backend/tests/test_repositories_logs.py:32` | DYNAMIC |
| `test_clean_table` | 2 | test | `backend/src/apps/crawler/cattle_global/tests/test_fetch_failure_no_clear.py:404` | (4c) |
| `test_clean_table` | 2 | test | `backend/src/apps/crawler/cattle_global/tests/test_fetch_failure_no_clear.py:412` | (3c) |
| `us_pdsi_state` | 2 | source | `backend/src/apps/crawler/cattle_global/api/climate_extra.py:112` | (6c) |
| `us_pdsi_state` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/pasture_pdsi_adapter.py:142` | (6c) |
| `wasde_data` | 2 | source | `backend/src/apps/crawler/cattle_global/application/handlers/wasde_handler.py:27` | (7c) |
| `wasde_data` | 2 | source | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/wasde_collector.py:41` | (7c) |
| `wechat_oa_prices` | 2 | source | `backend/src/apps/business_crawler/infrastructure/crawlers/niuxiaohao/crawler.py:840` | (24c) |
| `wechat_oa_prices` | 2 | source | `backend/src/apps/crawler/api/controllers_wechat_oa_prices.py:37` | (24c) |

## 附录 B：实库有表 / 代码无建表点（完整清单）

| 出现库数 | 表名                                                |
| -------- | --------------------------------------------------- |
| 3        | `shipping_crawl_logs`                               |
| 2        | `alembic_version`                                   |
| 2        | `b3_bgi_futures`                                    |
| 2        | `backtest_history`                                  |
| 2        | `crawl_log`                                         |
| 2        | `factor_analysis_results`                           |
| 2        | `factor_definitions`                                |
| 2        | `forecast_reconciliation`                           |
| 2        | `generated_table`                                   |
| 2        | `ibge_slaughter_monthly`                            |
| 2        | `ibge_slaughter_state`                              |
| 2        | `ipea_abate12_abpebo12`                             |
| 2        | `ipea_abate12_abpebv12`                             |
| 2        | `ipea_abate12_abpeno12`                             |
| 2        | `ipea_abate12_abpeva12`                             |
| 2        | `ipea_abate12_abqubo12`                             |
| 2        | `ipea_abate12_abqubv12`                             |
| 2        | `ipea_abate12_abquno12`                             |
| 2        | `ipea_abate12_abquva12`                             |
| 2        | `ipea_deral12_prbgo12`                              |
| 2        | `ipea_ifs12_beefb12`                                |
| 2        | `llm_prompt_templates`                              |
| 2        | `llm_providers`                                     |
| 2        | `llm_usage_logs`                                    |
| 2        | `macro_source_data`                                 |
| 2        | `market_insight_audit_logs`                         |
| 2        | `market_insight_forecast_versions`                  |
| 2        | `minerva_price_index`                               |
| 2        | `profit_records`                                    |
| 2        | `quant_alert_channel_settings`                      |
| 2        | `quant_alert_events`                                |
| 2        | `quant_backtest_comparisons`                        |
| 2        | `quant_backtest_orders`                             |
| 2        | `quant_backtest_positions`                          |
| 2        | `quant_backtests`                                   |
| 2        | `quant_exchange_account`                            |
| 2        | `quant_experiment`                                  |
| 2        | `quant_experiment_result`                           |
| 2        | `quant_notification_config`                         |
| 2        | `quant_paper_orders`                                |
| 2        | `quant_paper_positions`                             |
| 2        | `quant_signal_log`                                  |
| 2        | `quant_strategies`                                  |
| 2        | `quant_strategy_notification`                       |
| 2        | `quant_strategy_positions`                          |
| 2        | `quant_strategy_trades`                             |
| 2        | `quant_strategy_versions`                           |
| 2        | `quant_workflow`                                    |
| 2        | `quant_workflow_log`                                |
| 2        | `quant_workflow_node_output`                        |
| 2        | `quant_workflow_run`                                |
| 2        | `sktime_bias_reviews`                               |
| 2        | `sktime_impulse_scenarios`                          |
| 2        | `sktime_model_records`                              |
| 2        | `sktime_prediction_records`                         |
| 2        | `sktime_templates`                                  |
| 2        | `sktime_versions`                                   |
| 1        | `_meta_crawl`                                       |
| 1        | `_meta_table_info`                                  |
| 1        | `_meta_translation`                                 |
| 1        | `amo`                                               |
| 1        | `ao_aao`                                            |
| 1        | `articles_archive`                                  |
| 1        | `articles_fts`                                      |
| 1        | `articles_fts_config`                               |
| 1        | `articles_fts_content`                              |
| 1        | `articles_fts_data`                                 |
| 1        | `articles_fts_docsize`                              |
| 1        | `articles_fts_idx`                                  |
| 1        | `atl_sst`                                           |
| 1        | `aus_export_price_idx`                              |
| 1        | `aus_meat_prod_v2`                                  |
| 1        | `aus_slaughter_v2`                                  |
| 1        | `bulk_test_items`                                   |
| 1        | `cattle_beef_trade`                                 |
| 1        | `cattle_farm_meat_prod`                             |
| 1        | `cattle_inventory`                                  |
| 1        | `cattle_supply_disp`                                |
| 1        | `china_beef_cost_benefit`                           |
| 1        | `comments`                                          |
| 1        | `currencies`                                        |
| 1        | `ea_wr`                                             |
| 1        | `euro_beef_trade`                                   |
| 1        | `euro_cattle_herds_v2`                              |
| 1        | `euro_crop_price`                                   |
| 1        | `euro_fatprot`                                      |
| 1        | `euro_meat_balance`                                 |
| 1        | `euro_meat_prod`                                    |
| 1        | `euro_milk`                                         |
| 1        | `euro_milk_price`                                   |
| 1        | `euro_pig_herds`                                    |
| 1        | `euro_price_idx`                                    |
| 1        | `euro_slaughter`                                    |
| 1        | `fao_prices`                                        |
| 1        | `fao_production_crops_livestock_e_areacodes`        |
| 1        | `fao_production_crops_livestock_e_elements`         |
| 1        | `fao_production_crops_livestock_e_flags`            |
| 1        | `fao_production_crops_livestock_e_itemcodes`        |
| 1        | `farm_prices`                                       |
| 1        | `fetch_state_v1_backup`                             |
| 1        | `frozen_meat_stocks`                                |
| 1        | `inac_annual_slaughter_faenaxdpto_1991_al_2000`     |
| 1        | `inac_annual_slaughter_faenaxdpto_2001`             |
| 1        | `inac_annual_slaughter_faenaxdpto_2002_en_adelante` |
| 1        | `inac_exportacion_destino`                          |
| 1        | `inac_exportacion_evolucion`                        |
| 1        | `inac_exportacion_exportador`                       |
| 1        | `inac_exportacion_ganado_en_pie`                    |
| 1        | `inac_exportacion_mercados`                         |
| 1        | `inac_exportacion_producto`                         |
| 1        | `inac_faena_bovinos_mensual`                        |
| 1        | `inac_faena_edad`                                   |
| 1        | `inac_faena_especie`                                |
| 1        | `inac_faena_establecimiento`                        |
| 1        | `inac_faena_establecimiento_mes`                    |
| 1        | `inac_faena_peso_categoria`                         |
| 1        | `inac_faena_peso_especie`                           |
| 1        | `inac_precios`                                      |
| 1        | `inac_precios_cuero`                                |
| 1        | `inac_precios_equinos`                              |
| 1        | `inac_precios_minorista`                            |
| 1        | `inac_rhe_bovinos`                                  |
| 1        | `inac_rhe_ovinos`                                   |
| 1        | `inac_weekly_dressing_dcp3_bdd`                     |
| 1        | `inac_weekly_slaughter_bovinos`                     |
| 1        | `inac_weekly_slaughter_ovinos`                      |
| 1        | `insight_user_states`                               |
| 1        | `iod`                                               |
| 1        | `iod_weekly`                                        |
| 1        | `ipcva_avg_weights`                                 |
| 1        | `ipcva_consumer_prices`                             |
| 1        | `ipcva_consumption`                                 |
| 1        | `ipcva_precios_gancho`                              |
| 1        | `ipcva_precios_pie`                                 |
| 1        | `ipcva_production`                                  |
| 1        | `livestock_value_head`                              |
| 1        | `mag_analitico_precios`                             |
| 1        | `mag_arrendamientos`                                |
| 1        | `mag_entrada_consignatario`                         |
| 1        | `mag_entrada_provincia`                             |
| 1        | `mag_igmag`                                         |
| 1        | `mag_novillitos_401`                                |
| 1        | `mag_precios_categoria`                             |
| 1        | `mag_precios_ruca`                                  |
| 1        | `mag_resumen_precios`                               |
| 1        | `mag_totales_cabezas`                               |
| 1        | `magyp_cattle_price`                                |
| 1        | `magyp_cattle_slaughter`                            |
| 1        | `magyp_industry_indicators`                         |
| 1        | `magyp_international_price`                         |
| 1        | `magyp_mercosur_price`                              |
| 1        | `magyp_monthly_summary`                             |
| 1        | `market_insight_customs`                            |
| 1        | `market_insight_huiyi`                              |
| 1        | `market_insight_mofcom`                             |
| 1        | `mei`                                               |
| 1        | `mjo_rmm`                                           |
| 1        | `mjo_vp200`                                         |
| 1        | `mla_report10_nlrs_slaughter`                       |
| 1        | `mla_report1_exports`                               |
| 1        | `mla_report3_slaughter_prod`                        |
| 1        | `mla_report4_yardings`                              |
| 1        | `mla_report5_indicators_by_indicator`               |
| 1        | `mla_report6_indicators_by_saleyard`                |
| 1        | `mla_report7_global_cattle`                         |
| 1        | `mla_report8_us_domestic`                           |
| 1        | `mla_report9_us_import`                             |
| 1        | `nao`                                               |
| 1        | `nasa_gistemp`                                      |
| 1        | `nass_cattle_data`                                  |
| 1        | `nino34_bom`                                        |
| 1        | `nino_sst`                                          |
| 1        | `nino_weekly`                                       |
| 1        | `nz_livestock`                                      |
| 1        | `nz_weekly_slaughter`                               |
| 1        | `olr`                                               |
| 1        | `omi_daily`                                         |
| 1        | `oni`                                               |
| 1        | `pac_warmpool`                                      |
| 1        | `page_test_items`                                   |
| 1        | `pdo`                                               |
| 1        | `profit_drafts`                                     |
| 1        | `qbo`                                               |
| 1        | `report2_herd`                                      |
| 1        | `romi_daily`                                        |
| 1        | `roni`                                              |
| 1        | `scheduled_tasks`                                   |
| 1        | `soi`                                               |
| 1        | `soi_daily`                                         |
| 1        | `soi_lp_monthly`                                    |
| 1        | `statcan_crop_acreage`                              |
| 1        | `statcan_hog_carcass_grades`                        |
| 1        | `statcan_hog_stats`                                 |
| 1        | `statcan_seed_crush`                                |
| 1        | `statcan_sheep_supply_disp`                         |
| 1        | `tags`                                              |
| 1        | `teleconn`                                          |
| 1        | `test_items`                                        |
| 1        | `tna_tsa`                                           |
| 1        | `tni`                                               |
| 1        | `trash`                                             |
| 1        | `uk_deadweight_prices`                              |
| 1        | `uk_retail_prices`                                  |
| 1        | `uk_slaughterings`                                  |
| 1        | `usda_cattle_all_inventory`                         |
| 1        | `usda_cattle_calf_crop`                             |
| 1        | `usda_cattle_cows`                                  |
| 1        | `usda_cattle_feeding`                               |
| 1        | `usda_cattle_heifers`                               |
| 1        | `usda_cattle_inshipments`                           |
| 1        | `usda_cattle_inventory`                             |
| 1        | `usda_cattle_marketings`                            |
| 1        | `usda_cattle_operations`                            |
| 1        | `usda_cattle_steers`                                |
| 1        | `usda_dairy_annual`                                 |
| 1        | `usda_dairy_cows_state`                             |
| 1        | `usda_dairy_milk_prod`                              |
| 1        | `usda_dairy_milk_supply`                            |
| 1        | `usda_dairy_product_supply`                         |
| 1        | `usda_dairy_situation`                              |
| 1        | `usda_feeder_supply`                                |
| 1        | `usda_heifers_herd`                                 |
| 1        | `usda_livestock_prices`                             |
| 1        | `usda_livestock_slaughter`                          |
| 1        | `usda_meat_stats`                                   |
| 1        | `usda_meat_supply`                                  |
| 1        | `usda_slaughter_avg_dressed_weight`                 |
| 1        | `usda_slaughter_avg_live_weight`                    |
| 1        | `usda_slaughter_calves_commercial`                  |
| 1        | `usda_slaughter_cattle_commercial`                  |
| 1        | `usda_slaughter_cattle_fi`                          |
| 1        | `usda_slaughter_hogs_fi`                            |
| 1        | `usda_slaughter_pct_change`                         |
| 1        | `usda_slaughter_red_meat_comm`                      |
| 1        | `usda_slaughter_red_meat_prod`                      |
| 1        | `usda_slaughter_red_meat_prod_state`                |
| 1        | `usda_slaughter_sheep_fi`                           |
| 1        | `usda_wholesale_prices`                             |
| 1        | `whwp`                                              |
| 1        | `企查查基础数据`                                    |
| 1        | `客户档案列表`                                      |

## 附录 C：库清单（表数 / 体积）

| 库                                                              | 表数 | 字节      |
| --------------------------------------------------------------- | ---- | --------- |
| `data/app/article_management.db`                                | 5    | 73728     |
| `data/app/backups/unified_backup_before_biz_req_no_20260912.db` | 59   | 5959680   |
| `data/app/base_data.db`                                         | 6    | 450560    |
| `data/app/beef.db`                                              | 1    | 24576     |
| `data/app/customer_management.db`                               | 2    | 1921024   |
| `data/app/datacenter.db`                                        | 3    | 49152     |
| `data/app/global_psd.db`                                        | 7    | 909312    |
| `data/app/iam.db`                                               | 4    | 57344     |
| `data/app/logs.db`                                              | 10   | 54501376  |
| `data/app/market_insight.db`                                    | 6    | 23830528  |
| `data/app/market_prices.db`                                     | 3    | 822632448 |
| `data/app/overseas_live_cattle.db`                              | 0    | 819200    |
| `data/app/profit_analysis.db`                                   | 3    | 77824     |
| `data/app/shipping_freight.db`                                  | 4    | 17674240  |
| `data/app/unified.db`                                           | 62   | 5959680   |
| `data/cattle_global/_ibge_tmp.db`                               | 18   | 78942208  |
| `data/cattle_global/cattle_argentina.db`                        | 30   | 65474560  |
| `data/cattle_global/cattle_australia.db`                        | 21   | 214024192 |
| `data/cattle_global/cattle_brazil.db`                           | 19   | 85168128  |
| `data/cattle_global/cattle_canada.db`                           | 17   | 49745920  |
| `data/cattle_global/cattle_climate.db`                          | 43   | 47964160  |
| `data/cattle_global/cattle_comtrade.db`                         | 4    | 11882496  |
| `data/cattle_global/cattle_europe.db`                           | 21   | 246009856 |
| `data/cattle_global/cattle_fao.db`                              | 8    | 592601088 |
| `data/cattle_global/cattle_global.db`                           | 2    | 3166208   |
| `data/cattle_global/cattle_japan.db`                            | 7    | 7073792   |
| `data/cattle_global/cattle_korea.db`                            | 4    | 49152     |
| `data/cattle_global/cattle_mexico.db`                           | 4    | 69632     |
| `data/cattle_global/cattle_new_zealand.db`                      | 5    | 6033408   |
| `data/cattle_global/cattle_paraguay.db`                         | 4    | 102400    |
| `data/cattle_global/cattle_uk.db`                               | 7    | 23728128  |
| `data/cattle_global/cattle_uruguay.db`                          | 29   | 96931840  |
| `data/cattle_global/cattle_usa.db`                              | 60   | 221622272 |
| `data/cattle_global_jobs.db`                                    | 1    | 16384     |
| `data/crawler/industry_news.db`                                 | 23   | 12451840  |
| `data/crawler/beeftochina_prices.db`                            | 0    | 4096      |
| `data/crawler/mooket_products.db`                               | 3    | 501313536 |
| `data/crawler/roujiaosuo_products.db`                           | 1    | 111562752 |
| `data/crawler/wechat_miniapp.db`                                | 3    | 25210880  |
| `data/crawler/wechat_oa.db`                                     | 1    | 83079168  |
| `data/scheduler/scheduler.db`                                   | 1    | 12288     |
