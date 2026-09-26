# G04 入口门 · 决策证据包（同名表 / 动态表 / fetch_state / 0 字节库）

生成日期：2026-09-26 ｜ 任务 G04-入口门 ｜ 负责：gstack-investigator ｜ **全程只读** 上游依赖：G01 `docs/migrations/schema-diff.md`（996 行）、G02 `backend/src/db/migrations/`（runner + README）+ `backend/scripts/migrate.py`。

> **本包的方法学**：所有库均以只读 URI `file:<path>?mode=ro` 打开（`sqlite3.connect(...,uri=True)`），**未对 `data/` 下任何文件执行 CREATE/ALTER/INSERT/UPDATE/DELETE/PRAGMA 写/VACUUM**。表清单/列集/行数/唯一索引来自 `PRAGMA table_info`、`PRAGMA index_list`、`SELECT COUNT(*)`；"最后写入"由**表内时间列 MAX** + **库文件 mtime** 双判据推断（判据逐处写明）。动态表差集由正则 `CREATE\s+TABLE\s+(IF NOT EXISTS)? 名` 覆盖 `backend/src`、`backend/scripts`、`scripts`、`src`、`backend/tests` 复算，并与 G01 §4.2 对表。复现命令见每节末尾。

---

## 0. TL;DR（4 行拍板）

1. **Q1 同名表** → **按库建表（per-DB shape），不做统一形状**：真正跨库形状冲突的只有 `products`(4 库 4 形) / `prices`(2 库 2 形) / `articles`(3 库 3 形) 三张，且分属"主数据 / 站点价格 / 资讯 / CMS"四种语义；`mooket_macro_data` 只是**列序**不同（列集一致），其余 10 张根本不在多库出现。
2. **Q2 动态表** → **白名单冻结 + 保留运行时建表，不逐个改造**：所谓"241 张无建表点"是静态扫描的假象 —— 它们**由代码用参数化 f-string DDL 建**（`brazil_ipea.py:62`、`australia_mla.py:955` 等），表名集合**可枚举**（`IPEA_SERIES` 10 项、`REPORT_UNIQUE_KEYS` 等字典），迁移框架本就无法表达运行期参数化表名。
3. **Q3 `fetch_state` 系列** → **v1/v2 并存保留，不统一、不迁移、不双写**：v1→v2 只是 `australia_mla` **单一 adapter** 的演进（已在其库内完成重命名+建 v2），其余 **22 个 adapter 仍在写 v1** 且是近 24h 内活跃写入；两者是**两张不同的表**，不能合并。
4. **Q4 8 个 0 字节库** → **7 个判定"死文件/orphan"（无人引用+无数据+备份也空，建议归档但本任务不删）**；**唯一例外 `data/app/data_sources.db` 判定"待初始化/未激活"**（代码确实解析该路径 `repositories.py:399`，但无数据、备份亦空）。

> 只读这 4 行即可对四问拍板；下方 Q1–Q4 提供可复现证据与"如果选 X，G04 三批会怎样"。

---

## Q1 · 同名表跨库多形态："按库建表" 还是 "统一形状"？

### ① 现状证据

**A. 范围收敛**：G01 标出"被 ≥2 份代码 DDL 声明"的 40 张同名表，其中"代码内部列集就不一致"的 14 张。我用只读扫描把"同名 + 跨**实库**多形"也算了进来：全库（非空 41 库）共 **379 个不同表名**，其中 **83 个出现在 ≥2 个库**。把两者交叉后，**只有 3 张表是真·活跃数据 + 跨库列集不同**，1 张仅列序不同，其余 10 张根本只在单一库里存在。

**B. 14 张"代码内部不一致"表 × 实库事实（逐表裁决）**

| 表 | 出现的实库数 | 实库形状 | 跨库列集冲突 | 裁决 |
| --- | --- | --- | --- | --- |
| `products` | **4** | 8c/9c/8c/19c(CJK) | **是（4 形）** | ❌ **按库拆表**：主数据 vs 站点目录 vs 中文报价，语义不同 |
| `prices` | **2** | 16c / 11c | **是（2 形）** | ❌ **按库拆表**：统一价格库 vs mooket 专项（含 `spot_price`） |
| `articles` | **3** | 15c/14c/19c | **是（3 形）** | ❌ **按库拆表**：CMS 文章 vs 资讯 vs 采集原文(+FTS) |
| `mooket_macro_data` | **2** | 23c / 23c | **否（仅列序）** | ⚠️ **同一张表、列序不同的两份**；但**两份代码 DDL(19c/12c) 都已过时**，实库曾被列迁移加过 4 列 |
| `wechat_oa_prices` | 1 | 24c | 否 | ✅ 单库；代码两处 DDL 仅列序不同 → 收口时统一列序 |
| `ams_lmr_boxed_beef_cuts` | 1 | 13c | 否 | ⚠️ 单库；同文件 V1(12c)先跑定形，V2(13c)靠在线补列 `_migrate_cuts_dimension` |
| `monitor_change_records` | 1 | **9c** | 否 | ⚠️ **source DDL(8c) 过时**：实库多 `change_details` → 以实库为准补齐 |
| `monitor_schedule_config` | 1 | 11c | 否 | ✅ 单库；代码/实库仅列序不同 |
| `monitor_enterprises` | 1 | 13c | 否 | ✅ source 与实库一致（差异项来自测试桩） |
| `market_import_monthly` | 1 | 12c | 否 | ✅ source 与实库一致（11c 来自测试） |
| `mexico_slaughter` | 1 | 10c | 否 | ✅ 两 adapter 列集一致（9c 来自测试） |
| `fetch_state` | **13** | 7c | **否（13 库全 7c）** | ✅ **无漂移**（详见 Q3） |
| `shipping_routes` | **3** | 10c | 否 | ✅ 三库全一致（6c 来自测试 conftest） |
| `test_clean_table` | 0 | — | — | ⚪ **测试专用表，任何实库都没有** → 不入 G04 |

**C. 三张真·冲突表的逐库细节（列集差异 + 行数 + 最后写入 + 唯一索引）**

`products`（4 库 4 形；union=31 列，公共列仅 1 个 `id`）：

| 库 | 列数 | CJK | 行数 | 最后写入（判据） | 唯一索引 | 语义 |
| --- | --- | --- | --- | --- | --- | --- |
| `data/app/base_data.db` | 8 | 否 | 539 | 2026-03-03（`created_at` MAX） | `UNIQUE(product_name)` | **产品主数据**（`vat_rate`/`meat_type`/`is_active`） |
| `data/app/market_prices.db` | 9 | 否 | 3,088 | 2026-09-21（`created_at`） | `UNIQUE(sku_code)` | 站点采集产品目录（`data_source`/`sku_code`） |
| `data/crawler/mooket_products.db` | 8 | 否 | 198 | 2026-06-26（`updated_at`） | `UNIQUE(sku_code)` | **与 market_prices 近重复**（少 `data_source`）→ 这对才是真漂移 |
| `data/crawler/roujiaosuo_products.db` | 19 | **是** | 262,811 | 无时间列（库 mtime 2026-09-01） | 复合 `UNIQUE(厂号,产品名称,产品分类,供货类型,产地,价格,价格单位,数量,数量单位,仓库,更新时间)` | 中文肉品报价（刻意不同） |

`prices`（2 库 2 形；union=18，公共列 9）：

| 库 | 列数 | 行数 | 最后写入 | 唯一索引 | 差异列 |
| --- | --- | --- | --- | --- | --- |
| `data/app/market_prices.db` | 16 | 883,213 | 2026-09-24（`created_at`） | 复合 `UNIQUE(sku_code,factory_code,date,supply_type,price,grade,currency_type)` | 独有 `grade,currency_type,spec,warehouse,quantity,supply_type` |
| `data/crawler/mooket_products.db` | 11 | 40,560 | 2026-06-26（`created_at`） | 无 | 独有 `spot_price,updated_at` |

`articles`（3 库 3 形；union=28，公共列 8）：

| 库 | 列数 | 行数 | 最后写入 | 唯一索引 | 差分列（摘） |
| --- | --- | --- | --- | --- | --- |
| `data/app/article_management.db` | 15 | 2 | 2026-05-04（`publish_time`） | `UNIQUE(id)` | `cover,tags,status,author,view_count,like_count,updated_at` → **CMS** |
| `data/app/beef.db` | 14 | 43 | 2026-07-31（`crawled_at`） | 无 | `url,crawl_time,product_type,is_junk,metadata` → **资讯爬取** |
| `data/crawler/beef_cattle_articles.db` | 19 | 3,093 | 2026-09-01（`crawl_time`） | `UNIQUE(url_hash)`、`UNIQUE(url)` | `url_hash,content_fetched_at,images_dir,pdf_urls,pdf_count,file_urls,file_info` → **采集原文** + 5 张 `articles_fts*` 影子表 |

**D. 额外的同名跨库冲突（G01 的 40 张之外，我扫描时新发现，供裁决时一并考虑）**：`crawl_checkpoint`（16 库，2 形：`unified.db` 8c vs cattle_global 7c）、`categories`（`article_management` 6c vs `base_data` 6c，不同语义）、`quant_paper_orders`（`unified.db` 17c vs 备份 16c，多 `biz_req_no`）。

**复现**：

```bash
# 逐库表结构/行数/唯一索引/列集快照（只读）
PYTHONPATH=. python /tmp/g04_inventory.py     # 脚本见文末附录·复现脚本
python /tmp/g04_multi.py                       # 2 库以上同名表
python /tmp/g04_deep.py                        # 目标表逐库列集/行数/最后写入 + 列集差集
```

### ② 可选策略

| 策略 | 怎么做 | 成本 | 风险 | 回滚 |
| --- | --- | --- | --- | --- |
| **S1 按库建表**（推荐） | `migrations/<库键>/0001_*.sql` 内**各自**声明该库的 `products/prices/articles` 形状；同名表在 `migrations/` 里就是不同文件、绑定各自库键 | 低（照抄实库形状） | 低：不动数据、不动代码语义 | **易**：删迁移目录即回退（业务代码仍自己建表） |
| S2 统一形状 | 定一个"超集" `products`（合并 31 列）+ 各库 `ALTER TABLE ADD COLUMN` 补齐 | 高（列迁移 + 数据回填 + 前端多站点适配） | **高**：`roujiaosuo` 中文列名与 `base_data` 主数据无法共存；改动 4 个跑着的采集器 | 难：列迁移不可逆（本项目无远端、无 CI，数据仅本机一份） |
| S3 全白名单冻结（不动同名表） | 把同名表整批排除在 G04 之外，只收口新表 | 最低 | 中：`unified/market_prices` 等核心库继续"谁先跑谁定 schema"，ADR-036 终态达不到 | 易 |

### ③ 推荐：S1 按库建表

**理由**（每条有据）：(a) 三张冲突表分属**互不相干的业务域**（主数据 `vat_rate`、中文报价、CMS `status/author`），统一形状等于强行合并不相关实体；(b) 真正像"漂移"的只有 `market_prices.products`(9c) ↔ `mooket_products.products`(8c) 这一对（差 `data_source`），可留待后续单独立项，不该拖住整批；(c) `mooket_macro_data` 只是列序，**无需拆表**，只需修正过时的代码 DDL；(d) 按库建表**零数据风险**、可整目录回滚，契合"不可逆损坏是头号风险"。

### ④ 如果选 S1，G04 三批会变成什么样

- **第 1 批 `data/app/*`**：`products`/`prices`/`articles` 各写进对应库键目录 —— `migrations/app/base_data/`、`migrations/app/market_prices/`、`migrations/app/article_management/`、`migrations/app/beef/`（后两者 `articles` 形状不同、文件不同）。**无跨库合并步骤**。
- **第 2 批 `data/crawler/*`**：`migrations/crawler/mooket_products/`（products 8c + prices 11c）、`migrations/crawler/roujiaosuo_products/`（products 19c 中文）、`migrations/crawler/beef_cattle_articles/`（articles 19c + 5 张 FTS 影子表，FTS 需单独处理，见 §5）。
- **第 3 批 `data/cattle_global/*`**：几乎不受 Q1 影响（同名表冲突主要在 app/crawler）。`market_prices` 若属 app 批，则第 3 批只管国别库。

---

## Q2 · 241 张"实库有表但代码无建表点"：死表 vs 活表？

### ① 现状证据

**A. "无建表点"是静态扫描假象 —— 代码确实在建它们。** 我用参数化 DDL 反查，证实这些表由 **f-string / 字典驱动的 `CREATE TABLE`** 创建（G01 §4.2 的猜测被我证实并具体化）：

```
backend/src/.../adapters/brazil_ipea.py:62         CREATE TABLE IF NOT EXISTS {table_name}   ← IPEA_SERIES 10 项
backend/src/.../adapters/australia_mla.py:955      CREATE TABLE IF NOT EXISTS "{safe_table}"
backend/src/.../adapters/argentina_ipcva.py:825    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" (...)'
backend/src/.../adapters/argentina_mag.py:1207     同型
backend/src/.../adapters/argentina_magyp.py:679    同型
backend/src/.../adapters/canada_adapter.py:134     同型
backend/src/.../adapters/climate_adapter.py:1489/1533  同型
backend/src/.../adapters/eurostat_agri.py:488      同型
backend/src/.../adapters/eurostat_comext.py:285/513 同型
backend/src/.../adapters/eurostat_herds.py:190     同型
backend/src/.../adapters/faostat_adapter.py:109    同型
backend/src/.../adapters/agridata_adapter.py:812   同型
backend/src/.../adapters/new_zealand_adapter.py:397/531 同型
backend/src/apps/code_generator/infrastructure/db_introspector.py:395  f"CREATE TABLE IF NOT EXISTS {table_name}"
```

表名字面量虽不在 DDL 串里，但**在常量字典里可枚举**：`brazil_ipea.py:26 IPEA_SERIES`（`ipea_*` 10 张）、`australia_mla.py:93 REPORT_UNIQUE_KEYS`（`mla_report*` 10 张）等。

**B. 复算差集与分布**（我的口径：非空库、排除 `data/app/backups/`、排除 `sqlite_*`）：**237 张**（G01 口径含备份库为 241，差异来自是否含 `backups/` 与测试目录）。按库分布 Top：

| 库                                       | 张数 | 库                                     | 张数  |
| ---------------------------------------- | ---- | -------------------------------------- | ----- |
| `data/app/unified.db`                    | 45   | `data/cattle_global/cattle_brazil.db`  | 13    |
| `data/cattle_global/cattle_usa.db`       | 35   | `data/cattle_global/_ibge_tmp.db`      | 13    |
| `data/cattle_global/cattle_climate.db`   | 28   | `data/cattle_global/cattle_canada.db`  | 12    |
| `data/cattle_global/cattle_argentina.db` | 25   | `data/cattle_global/cattle_europe.db`  | 9     |
| `data/cattle_global/cattle_uruguay.db`   | 25   | `data/crawler/beef_cattle_articles.db` | 7     |
| `data/cattle_global/cattle_australia.db` | 14   | 其余 12 库                             | ≤5 各 |

**C. 死/活判定**：**活表 206 张（有数据）/ 死表 31 张（0 行）**。

活表 Top（行数）：`mla_report6_indicators_by_saleyard` 1,337,804；`euro_meat_prod` 516,035；`inac_weekly_dressing_dcp3_bdd` 440,879；`nass_cattle_data` 423,560；`mag_analitico_precios` 232,821；`ibge_slaughter_monthly` 214,332（跨 2 库）；`uk_deadweight_prices` 139,507；`euro_pig_herds` 137,401……

活表按命名前缀分组：**`usda_*` 34、`inac_*` 25、`mag_*` 10、`ipea_*` 10、`mla_*` 9、`euro_*` 9、`articles_*`(FTS) 6、`ipcva_*` 6、`magyp_*` 6、`sktime_*` 6、`fao_*` 5、`statcan_*` 5、`quant_*` 5、`market_*` 5、`cattle_*` 4**，其余为个位数（`nino_*`/`iod_*`/`soi_*` 等气候指数）。

死表 31 张里，多数是**ORM/Alembic 管理**（`data/app/unified.db` 的 `quant_*`/`sktime_*`/`backtest_history`/`factor_*` 等，被 `backend/src/db/models/*.py` 引用），属"已建但暂无数据"的正常状态，不是垃圾。

**D. 真正"零代码引用"的表只有 11 张**（连 grep 表名都搜不到）：

| 表 | 行数 | 库 | 性质 |
| --- | --- | --- | --- |
| `articles_fts` `_content` `_data` `_docsize` `_idx` `_config` | 3648/3648/204/3648/202/1 | `beef_cattle_articles.db` | **SQLite FTS5 影子表**（随虚拟表 `<articles>_fts` 自动建） |
| `企查查基础数据` | 474 | `data/app/customer_management.db` | 中文命名表（CRM） |
| `客户档案列表` | 532 | `data/app/customer_management.db` | 中文命名表（CRM） |
| `profit_drafts` | 1 | `data/app/logs.db` | 无引用 |
| `profit_records` | 0 | `logs.db`/`profit_analysis.db` | 0 行且无引用 |
| `scheduled_tasks` | 0 | `data/scheduler/scheduler.db` | 0 行且无引用 |
| `generated_table` | 0 | `data/app/unified.db` | 代码生成器模板产物 |

**复现**：`python /tmp/g04_q2.py`（差集+分布+死/活）、`python /tmp/g04_q2b.py`（死表清单 + 零引用清单）。

### ② 可选策略

| 策略 | 怎么做 | 成本 | 风险 | 回滚 |
| --- | --- | --- | --- | --- |
| **S1 白名单冻结 + 漂移探测**（推荐） | 把 237(241) 名字**快照**进一份 allowlist（带 owner+生成时间），G04 收口门整批放过；同时加一条"新表出现即告警"的探测（对比当天 `sqlite_master` 与基线），保证是**冻结而非失明** | 低（快照脚本半天） | 低：名字集合可枚举、运行期建表本就不归迁移框架管 | 易：allowlist 只是配置 |
| S2 逐个改造为静态迁移 | 把每个参数化 DDL 生成成 N 条静态 `CREATE TABLE` 写进 `migrations/<库键>/`，并删/关掉运行期建表 | **很高**（跨 16 国别库、上百张、需改 20+ adapter） | **高**：改采集器行为；`_ibge_tmp` 等临时库无稳定库键；误删 DDL 会打断在跑的采集 | 难 |
| S3 混合：只收口"有 schema 约束价值"的少数 | 把带 `UNIQUE`/FTS/被 API 分页读取的表（如 `mla_report6` 唯一键、`articles_fts`）纳入，其余冻结 | 中 | 中：需逐表判断哪些"有价值"，主观 | 中 |

### ③ 推荐：S1 白名单冻结 + 漂移探测

**理由**：(a) 这批表**不是"无管理"，而是"动态管理"**——名字来自 adapter 常量，改造收益低、风险高（直接碰在跑的采集器）；(b) 迁移框架**在设计上就无法表达运行期参数化表名**（runner 是静态 `NNNN_*.sql`），硬塞会把 16 国别库撑成大杂烩；(c) 只有在"零引用 11 张"上需要人工三分（FTS 影子表自动处理 / 中文表确认归属 / 空表确认可弃）。(d) `unified.db` 那 45 张属 **Alembic 整库管理**，本就该走 ORM 而非 G04，冻结最稳。

### ④ 如果选 S1，G04 三批会变成什么样

- **第 1 批 `data/app/*`**：`unified.db` 的 45 张动态表**整批冻结**（它已是 Alembic 库、有 `alembic_version=fc60ce8cc6b0`，runner 会因版本权威护栏拒绝 apply —— 恰好证明它不该进 G04）。其余 app 库照迁。
- **第 2 批 `data/crawler/*`**：`beef_cattle_articles.db` 的 7 张里 6 张 FTS 影子表冻结（随虚拟表走），只迁 1 张业务表。
- **第 3 批 `data/cattle_global/*`**：**G04 只迁"有静态 `CREATE TABLE` 字面量"的表**（`fetch_state`/`_fetch_state`/`crawl_checkpoint`/`ams_lmr_*` 等）；`usda_*`/`inac_*`/`mag_*`/`ipea_*`/`mla_*`/`euro_*` 等 200+ 动态表**整批白名单冻结**。⚠️ 这样第 3 批的"危险度"从 G01 的 **高** 降到 **中** —— 因为最危险的部分（动态建表）被明确划出范围、变成一条 allowlist + 探测规则，而不是要"逐个改造"。

---

## Q3 · `fetch_state` 系列的演进形态：v1 → v2 是否已完成？

### ① 现状证据

**A. 存在两张不同的表，不是一张表的两份 DDL**：

| 表 | 键 | 出现库数 | 列集 | 谁建 |
| --- | --- | --- | --- | --- |
| `fetch_state`（**v1**） | `source,dataset,slice_key` | **13 库** | 7c：`source,dataset,slice_key,completed,row_count,updated_at,last_data_date` | ~23 个 adapter（21 份显式 + 2 份经共享 helper） |
| `_fetch_state` | `source_name` | **19 库** | 7c（含 etag/last_modified） | **唯一一处** `incremental_utils.py:56` |
| `fetch_state_v2` | `source,report_id,from_date,to_date` | **1 库**（`cattle_australia.db`） | 8c | **唯一一处** `australia_mla.py:355` |
| `fetch_state_v1_backup` | 同 v1 | **1 库**（`cattle_australia.db`） | 7c | `australia_mla.py:350` 重命名产物 |

**B. v1 是否已停写？——没有，反而在活跃写。** 各库 `fetch_state` 的"最后写入"（判据：表内 `updated_at` MAX 或 `last_data_date` MAX）：

| 库 | v1 行数 | v1 最后写入 | 库文件 mtime |
| --- | --- | --- | --- |
| `cattle_brazil.db` | 2,739 | **2026-09-26**（`last_data_date`） | 2026-09-26 |
| `cattle_usa.db` | 36 | 2026-07-07（`updated_at`） | 2026-09-26 |
| `cattle_uruguay.db` | 58 | 2026-09-25 | 2026-09-26 |
| `cattle_australia.db` | 3 | **2026-09-25**（`updated_at`，source=`australia_abs`） | 2026-09-26 |
| `cattle_comtrade.db` | 4,084 | 2026-09-18 | 2026-09-18 |
| `_ibge_tmp.db` | 2,738 | 2026-09-04 | 2026-09-04 |
| 其余 7 库 | 3–37 | 2026-07 ~ 2026-09 | 2026-09-14 |
| **13 库合计** | — | **跨库列集全为 7c、零漂移** | — |

**C. 代码里 v1/v2 的读写位置（`file:line`）**：

- **v1 写**：21 个 adapter 显式 `CREATE TABLE IF NOT EXISTS fetch_state`（`argentina_ipcva.py:109`、`argentina_mag.py:372`、`australia_abs.py:63`、`b3_beef_stocks_adapter.py:253`、`brazil_secex.py:138`、`canada_adapter.py:175`、`climate_adapter.py:449`、`comtrade_adapter.py:660/823`、`eurostat_*.py`、`fas_gats.py:160`、`grain_futures_adapter.py:110`、`new_zealand_adapter.py:115`、`pasture_*.py`、`remaining_sources.py:117`、`uruguay_adapter.py:276` ……）；2 个经共享 helper（`brazil_cepea.py`、`canada_slaughter_adapter.py`）。
- **v1 读/写（australia_abs）**：`australia_abs.py:63` 建表 → 库内 `fetch_state` 的 3 行 source 全是 `australia_abs`，**2026-09-25 写入**。
- **v2 建 + 迁移**：`australia_mla.py:334 _migrate_fetch_state()`（`:341` 查 v2 存在则跳过 → `:347` 查 v1 存在则 `:350` `ALTER TABLE fetch_state RENAME TO fetch_state_v1_backup` → `:355` 建 v2）。
- **v2 读**：`australia_mla.py:311` 与 `:401` `SELECT MAX(last_data_date) FROM fetch_state_v2 ...`（增量窗口）。
- **v2 写**：`australia_mla.py:1002 _write_fetch_state_aggregated()` → `:1018 INSERT OR REPLACE INTO fetch_state_v2`。
- **v2 引用面**：**只有 `australia_mla.py` 一个生产文件**（其余命中全在 `backend/tests/test_schema_migration.py` 与 `tests/test_data_integrity.py`）。

**D. `cattle_australia.db` 的实况**（v1/v2 并存的活样本）：

| 表                      | 行数 | 写者            | 最后写入       |
| ----------------------- | ---- | --------------- | -------------- |
| `fetch_state`           | 3    | `australia_abs` | **2026-09-25** |
| `fetch_state_v2`        | 141  | `australia_mla` | 2026-07-24     |
| `fetch_state_v1_backup` | 20   | （重命名保留）  | 2026-07-24     |

→ 同库里 **v1 与 v2 同时活着、由两个不同 adapter 各写各的**。

**复现**：`python /tmp/g04_deep.py`（含 `fetch_state*` 四表的逐库形状/行数/最后写入）；`grep -rn "fetch_state_v2" backend` 得 20+ 行命中。

### ② 可选策略

| 策略 | 怎么做 | 成本 | 风险 | 回滚 |
| --- | --- | --- | --- | --- |
| **S1 并存保留、不做迁移**（推荐） | 迁移里：13 库各建 v1（7c）、`cattle_australia` 另加 v2（8c）与保留 v1_backup；文档标注 "v2 仅 australia_mla 作用域" | 极低 | 极低：不碰任何数据/代码 | 易 |
| S2 全量 v1→v2 改造 | 把 22 个 adapter 都改成 v2 键，重写增量逻辑 | 高（改 22 个采集器 + 数据迁移） | **高**：键语义不同（v2 按 `report_id` 窗口），迁移历史 state 有丢增量边界风险 | 难 |
| S3 双写期过渡 | v1 与 v2 同时写，一段时间后切 v2 | 中 | 中：仍需改全部 adapter，且两套键无法一一映射 | 中 |

### ③ 推荐：S1 并存保留

**理由**：(a) v1 与 v2 **不是版本迭代关系而是两张不同的表**（键结构不同：v1 按 `source,dataset,slice_key`，v2 按 `source,report_id,from_date,to_date`），不存在"统一"这回事；(b) v1→v2 只是**单个 adapter（australia_mla）**的重构，且**已在该库内完成**（v2 有 141 行、v1_backup 20 行），无需再做；(c) v1 仍在 13 库活跃写入（`australia_abs` 昨晚还在写），**停写/删除会直接打断采集增量**；(d) 因此**无数据迁移、无双写期**。

### ④ 如果选 S1，G04 三批会变成什么样

- **第 1 批 `data/app/*`**：`global_psd.db` 的 `_fetch_state` 按 v1 形状迁。
- **第 2 批 `data/crawler/*`**：本批库基本不含 `fetch_state` 系（不影响）。
- **第 3 批 `data/cattle_global/*`**：**13 个国别库各迁 1 张 v1 `fetch_state`（7c，可复用同一份 SQL 文本，但各自写进各自库键目录）**；`cattle_australia` 额外迁 v2（8c）并**保留** `fetch_state_v1_backup`（它是备份，不迁、不删）。**没有"全库统一 state 表"这一步**。

---

## Q4 · 8 个 0 字节库的归属

### ① 现状证据（逐库一行）

判据说明：**"代码引用"** = 在 `backend/src`、`backend/scripts`、`scripts`、`src`、`backend/tests` 中对**该文件实际路径**的字面量/解析式引用（区分"同名但路径不同"，最易出错，已逐条核对解析目录）；**"备份"** = `database/backups/**` 与 `deliverables/**` 下同名文件的**表数**（不只大小）。

| # | 路径 | 8 文件 size | 代码引用（实际路径） | 测试引用 | catalog `data_class` | 同基名备份（表数） | 实际归属核对 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `data/app/cattle_korea.db` | **0** | **无**（`app/cattle_korea.db` 零命中；代码用 `DB_PATH_KOREA`→`data/cattle_global/cattle_korea.db`，`config.py:382`） | 无（`test_governance.py:97` 只造 `data/cattle_global/` 下的临时库） | `app` | `backups/app/cattle_korea/…` = **0 表** | 真库在 `cattle_global/`（49152B, 5 表，备份 5 表） | **死文件/orphan** |
| 2 | `data/app/cattle_paraguay.db` | **0** | **无**（同上，代码用 `DB_PATH_PARAGUAY`→`cattle_global/`，`config.py:374`） | 无 | `app` | `backups/app/cattle_paraguay/…` = **0 表** | 真库在 `cattle_global/`（102400B, 5 表） | **死文件/orphan** |
| 3 | `data/app/data_sources.db` | **0** | **有**：`backend/src/apps/crawler/infrastructure/repositories.py:399` `settings.DB_DIR_APP / "data_sources.db"`（`:400` 仅 `logger.warning`，`:410` 会 `sqlite3.connect` 打开） | 无 | `app` | `backups/app/data_sources/…` = **0 表** | **代码确实解析此精确路径**，但当前无数据、备份空 | **待初始化/未激活** |
| 4 | `data/cattle_fao.db` | **0** | **无**（无任何 `data/cattle_fao.db` 字面量；代码用 `DB_PATH_FAO`→`cattle_global/cattle_fao.db`，`config.py:398`。仅 `runner.py:34`/`README.md:23` 注释示例提到它） | 无 | `data_other` | `backups/data/cattle_fao/…` = **0 表**（真库 `cattle_global/cattle_fao.db` = 9 表、592MB） | 真库在 `cattle_global/`（592MB, 9 表） | **死文件/orphan** |
| 5 | `data/cattle_global/cattle_japan_estat.db` | **0** | **无**（全仓对 `cattle_japan_estat.db` 零命中；源名 `japan_estat` 在 `config.py:470` 映射到 `DB_PATH_JAPAN`→`cattle_japan.db`） | 无 | `cattle_global` | `backups/cattle_global/cattle_japan_estat/…` = **0 表** | **无任何数据版本**；`japan_estat` 数据实际落 `cattle_japan.db` | **死文件/orphan** |
| 6 | `data/cattle_global/unified.db` | **0** | **仅注释/文档**：`runner.py:21/33`（示例）、`scripts/restore_drill.py:61`（注释"是 0 张表的空库"）、`README.md:22`；**无写路径** | 无 | `cattle_global` | `backups/cattle_global/unified/…` = **0 表** | 真 `unified.db` 在 `data/app/`（63 表） | **死文件/orphan** |
| 7 | `data/cattle_mexico.db` | **0** | **无**（无 `data/cattle_mexico.db` 字面量；代码用 `DB_PATH_MEXICO`→`cattle_global/cattle_mexico.db`，`config.py:370`） | 无（测试用 `tmp_path/cattle_mexico.db`） | `data_other` | `backups/data/cattle_mexico/…` = **0 表**（真库 `cattle_global/cattle_mexico.db` = 5 表） | 真库在 `cattle_global/`（69632B, 5 表） | **死文件/orphan** |
| 8 | `data/cattle_paraguay.db` | **0** | **无**（同上，代码用 `DB_PATH_PARAGUAY`→`cattle_global/`） | 无 | `data_other` | `backups/data/cattle_paraguay/…` = **0 表**（真库 `cattle_global/cattle_paraguay.db` = 5 表） | 真库在 `cattle_global/` | **死文件/orphan** |

**关键旁证**：

- 前端 `src/api/system/cattle-global-scripts.ts` 的 `targetDb: 'cattle_fao.db' / 'cattle_mexico.db' / 'cattle_paraguay.db' / 'cattle_korea.db'` **是 UI 展示标签**（同字段还有 `'5个数据库'`、`'全部'`，见 `:330`/`:342`），**不是文件系统路径**，不构成对顶层 `data/*.db` 的引用。
- `check_cattle_governance.py:146-151` 专门断言顶层 `data/cattle_brazil.db`、`data/unified.db`、`data/cattle_global_jobs.db` **不应存在**（历史上顶层散落 db 是已知问题）。它**未**把本 8 个列入"应清理"名单；其中 `data/cattle_global_jobs.db` 目前确实仍在（16384B, 1 表，未在本任务 8 库内）。
- `runner` 库键 = `data/` 相对路径去 `.db`；8 个 0 字节库若不动，会给 G04 产生 8 个**空迁移目录**（`migrations/app/cattle_korea/` 等）。

**复现**：`python /tmp/g04_q4.py`（逐库 强/弱引用 + 备份）；`python /tmp/g04_bk.py`（备份表数）；`grep -rn "data/cattle_fao.db\|data/cattle_mexico.db" backend`。

### ② 可选策略

| 策略 | 怎么做 | 成本 | 风险 | 回滚 |
| --- | --- | --- | --- | --- |
| **S1 判定即止（本任务不删）**（推荐） | 记录判定；G04 迁移树**跳过**这 8 个库键（不产生空目录）；后续由用户决策是否归档 | 0 | 0（不动文件） | — |
| S2 移出 `data/` 到 `database/orphans/`（归档） | `git mv`/物理移动到归档目录，留一份 `ORPHANS.md` 说明 | 低 | 低-中：若有**未被我扫到**的隐式路径（如外部脚本）会断；`data_sources.db` 明确有代码路径，**不能**一起移 | 中（移回即可，但本项目无 git 远端 → 靠本机操作日志） |
| S3 原样纳入 G04（每个都建空迁移目录） | 8 个库键各出一个空迁移目录 | 低 | 低但**无用**：空目录会被 runner 视为"无待应用迁移"，纯噪音 | 易 |

### ③ 推荐：S1（本任务只判定不删除）；对 `data_sources.db` 需再补一条证据

- **7 个死文件**（#1/#2/#4/#5/#6/#7/#8）：**无人引用 + 无数据 + 备份也是 0 表**，且每个"真库"都在 `data/cattle_global/` 或 `data/app/` 另有一份非空版本 → 结论明确为 **orphan**。**建议**（非本任务执行）：在 G04 之外单独立一个小任务归档，`git mv` 前先跑一次"全仓+桌面脚本"引用扫描并留档。
- **`data/app/data_sources.db`**：**代码确实解析该精确路径**（`repositories.py:399`），但 `sqlite3.connect` 只在**真正被调用**时才建库 → 0 字节说明该仓储**当前未被任何请求触发**。判定为 **"待初始化/未激活"**，**不建议删除**（删了若有隐藏调用会报"文件不存在"）。
- **缺的证据（见 §5）**：`data_sources.db` 是否有生产路由真的实例化 `SQLiteDataSourceRepository`；8 个 orphan 是否被**仓库外**的桌面脚本/定时任务引用（我只扫了仓库内）。

### ④ 如果选 S1，G04 三批会变成什么样

- **G04 迁移树**：**跳过 8 个 0 字节库键** → 不出现 `migrations/app/cattle_korea/`、`migrations/cattle_fao/`、`migrations/cattle_global/unified/` 等 8 个空目录。
- **第 1 批 `data/app/*`**：`data_sources.db`（未激活）与 2 个 orphan 不迁；其余 14 个 app 库照常（G01 §6 第 1 批）。
- **第 2 批 `data/crawler/*`**：不受影响（8 个里没有 crawler 库）。
- **第 3 批 `data/cattle_global/*`**：`cattle_japan_estat.db`、`unified.db` 两个 orphan 不迁（易与"真 `cattle_japan.db`/`unified.db`"混淆，跳过可避免假库键）。

---

## 5. 未能证实 / 置信度声明

**A. 强结论（高置信，均由只读读数直接支撑）**

- Q1 的四张点名表跨库列集事实、行数、唯一索引、最后写入 —— 直接来自 `PRAGMA`/`COUNT`/`MAX()` 读数。
- Q2 "动态表由参数化 DDL 创建" —— 有 14+ 处 `file:line` 代码证据；"237 张/活 206/死 31/零引用 11" —— 复算脚本可重跑。
- Q3 v1 活跃（`australia_abs` 2026-09-25 写入）、v2 仅 `australia_mla` 使用、两者键不同 —— 代码 + 库内数据双证。
- Q4 7 个 orphan 的"无引用/无数据/备份 0 表" —— 三重判据一致。

**B. 推断（中置信，写明依据与不确定点）**

- **"最后写入时间"**：SQLite 无行级 mtime，我用**表内时间列 MAX** 推断；`roujiaosuo_products` 无任何时间列（只能用库 mtime 2026-09-01 粗略代表，**该库确实在被写**，因为 262,811 行且文件 106MB）。个别库的 `last_data_date` 是业务日期（如 `argentina` 的 `Nov-24`、`climate` 的 `2026-12`），**不等于写入时间**，仅作参考。
- **Q2 差集口径**：我算 237，G01 算 241，差 4 —— 来源是 (a) 是否含 `data/app/backups/` 那份库、(b) 是否含 test/script 目录。**结论方向不受影响**（都是"绝大多数代码在管、少数零引用"）。
- **"刻意 vs 漂移"的语义判定**：基于列名/唯一键/所在子系统推断（如 `base_data.products` 有 `vat_rate` ⇒ 主数据）。**没有**产品/需求文档佐证"这些差异是设计有意为之"。但我对 `market_prices.products` ↔ `mooket_products.products` 判为"真漂移"有强依据（列集几乎相同、`UNIQUE(sku_code)` 同、仅差 `data_source`）。

**C. 未证实 / 还缺什么证据（低置信，明确列出）**

1. **`data/app/data_sources.db`（Q4 #3）**：无法证实"是否真有生产请求走 `SQLiteDataSourceRepository`"。**缺**：路由/DI 里对 `SQLiteDataSourceRepository` 的实例化点、以及该功能是否已被移除。当前只能给"未激活"而非"死"。
2. **8 个 orphan 是否被仓库外引用（Q4）**：我只扫了 `backend/src`、`backend/scripts`、`scripts`、`src`、`backend/tests`。**缺**：桌面其他脚本、Windows 计划任务、`.env`/docker-compose 卷挂载中的路径。**未扫 `delivery/`、`deploy/`、`docker/`、`supabase/` 等目录中的路径字面量**。
3. **`articles` 的 FTS 影子表（Q1/Q2）**：`beef_cattle_articles.db` 的 `articles_fts*` 由 FTS5 虚拟表自动建，**我未确认**该虚拟表本身由哪段代码 `CREATE VIRTUAL TABLE`。**缺**：`CREATE VIRTUAL TABLE` 的 `file:line`。
4. **G01 的"40 张同名表"名册**：我**没有** G01 内部的机器可读清单（只有其 §3/附录 A 文本），因此我复算的是"跨实库同名"（83 张）与"代码内部不一致 14 张"，**未逐一对齐到 40**。**缺**：G01 生成 40 张名册的原始脚本/中间产物。
5. **`quant_paper_orders` 16c→17c 差异**（`unified.db` 多 `biz_req_no`）来自比对 `data/app/backups/…` 与 `unified.db`；**该 backup 是否代表历史而非"另一库"未核实**。

**D. 纪律声明**：本次**只读**；**未删除/移动/重命名任何文件**（含 8 个 0 字节库）；**未提交 git、未改任何生产代码**；临时脚本写入系统临时目录，**收工前已删除**（`git status` 仅剩 `src/types/import/auto-imports.d.ts`、`src/types/import/components.d.ts` 两项自动生成文件）。

---

## 附录 · 复现脚本清单

脚本临时位于 `%TEMP%`（`C:\Users\Scarcity\AppData\Local\Temp\`），均已删除。如需重放，按以下路径重建即可：

| 脚本 | 作用 |
| --- | --- |
| `g04_inventory.py` | 全 `data/**/*.db` 只读快照：表/列/行数/唯一索引/size/mtime → `g04_inventory.json` |
| `g04_multi.py` | 出现在 ≥2 库的同名表（形状数、CJK、行数、唯一索引） |
| `g04_deep.py` | Q1/Q3 目标表逐库：行数、列集、最后写入（表内时间列 MAX + 文件 mtime）、列集差集 |
| `g04_q2.py` | Q2：正则复算"代码声明的表名"，与实库差集 → 分布/死活/前缀分组 |
| `g04_q2b.py` | Q2：死表清单 + "零代码引用"清单 |
| `g04_q4.py` | Q4：8 个 0 字节库 强/弱引用 + catalog class + 同名备份 |
| `g04_bk.py` | Q4：`database/backups/**` 同名文件的**表数**（区分 4096B 空库 vs 非空） |
| `g04_recon.py` | catalog(48) vs 文件系统(49) 对账（差 1 = `data/app/backups/…`） |

统一运行前缀（read-only）：

```bash
cd /c/Users/Scarcity/Desktop/Data-analysis
PYTHONPATH=. C:/Users/Scarcity/.workbuddy/binaries/python/versions/3.13.12/python.exe "$TEMP/g04_xxx.py"
```
