# 审计：cattle_global 欧盟 / 墨西哥 tab 端到端不可更新项

> 审计日期：2026-09-08 范围：从「爬虫控制台触发更新」→「后端 collector/adapter 入库」→「前端从 DB 读取展示」全链路结论：欧盟链路整体通，但有 1 个数据口径硬伤 + 若干孤儿表；墨西哥链路出口通，但屠宰/存栏/分州/品类均结构性不可更新。

---

## 一、欧盟（EU）tab

### 链路通的部分 ✅

- 控制台两张卡片 `europe` / `agridata`（`src/api/system/cattle-global-scripts.ts:350`、`:733`）→ `POST /api/v1/cattle-global/fetch/europe`、`/fetch/agridata`（`backend/.../api/router.py:365`）可触发，已注册 `COLLECTOR_REGISTRY`。
- 两源共用 `data/cattle_global/cattle_europe.db`（246 MB，18 张表全部存在）。
- 前端 `aggregateCountryData('europe')` → `fetchCountryTables('europe')` → 通用 `GET /data/europe/{table}` 读取，字段映射一致（`euro_meat_prod.meat_zh` 等）。
- 下列表可正常端到端更新并展示：`euro_meat_prod`、`euro_slaughter`、`euro_milk`、`euro_cattle_herds_v2`、`euro_price_idx`、`euro_crop_price`、`euro_fatprot`、`euro_milk_price`、`agridata_beef_prices`、`agridata_cereal_prices`、`agridata_dairy_prices`、`agridata_raw_milk_prices`。

### 🔴 无法正确更新的项（数据口径硬伤）

**A. `comext_beef_trade` 实为「食品大类贸易」，非牛肉贸易**

- 根因：`backend/.../infrastructure/adapters/eurostat_comext.py:4-5,38` —— 主数据集 `DS-045409`（HS6 牛肉）自 2025 起 HTTP 404，降级到 `ext_lt_intratrd`（SITC 食品类）；`:52` `SITC_FOOD_LABEL = "Food, drinks and tobacco"`。
- 实测 DB：`comext_beef_trade.product` 唯一值为 `"Food, drinks and tobacco"`，共 7,968 行；HS6 牛肉编码（020110…）一个都没有。
- 前端：`extractors-extended.ts:1345` 把该标签映射为「食品、饮料与烟草」，但所在图表语义声称「牛肉贸易」（EU 出口/消费段），把欧盟全部食品贸易当牛肉展示。
- 影响：EU 出口/消费段数据**完全不可信**（量纲是食品大类，不是牛肉）。
- 修复方向：要么更名表/前端标签为「欧盟食品贸易」；要么另寻可用的 HS6 牛肉数据源（原 Eurostat 数据集已废弃）。

### 🟠 已采集但前端不展示（孤儿表，治理欠账）

| 表 | DB 行数 | 前端状态 | 依据 |
| --- | --- | --- | --- |
| `euro_meat_balance` | 4,275 | 无 consumer（`src/` 全树 grep 无引用） | 采集了但无图表 |
| `euro_pig_herds` | 存在 | `fetcher.ts:76` 列入 `SKIP_TABLES`；`extractors-extended.ts:1139` 注释「不用（不要猪羊）」 | 政策性跳过 |
| `agridata_pigmeat_prices` | 存在 | 无 extractor / 图表 | 政策（不要猪） |
| `agridata_sheep_prices` | 存在 | 无 extractor / 图表 | 政策（不要羊） |

> 这 4 张表「能入库但进不了前端」，属可用数据浪费 / 误导，非阻断性。

### 🟡 运行时风险（非结构性不可更新）

- `agridata` 源受 Eurostat/Agridata 限流（前端卡片 badge `限流429`），需合规 UA + 代理（`PROXY_HTTP`/`HTTP_PROXY`），否则部分价格表抓取失败。
- `euro_milk_price` / `euro_fatprot` / `euro_crop_price` 被 `freshness_scan` 标为 `annual`/`annual_slow`，上游滞后 1-2 年，看起来「陈旧」属正常。

---

## 二、墨西哥（Mexico）tab

### 链路通的部分 ✅

- 控制台卡片 `mexico`（`cattle-global-scripts.ts:785`）→ `POST /fetch/mexico` → `MexicoCollector`（source_name=`mexico`，`collectors/__init__.py:100` 注册）。
- **出口数据真实可用**：`mexico_exports` 表 69 行，UN Comtrade reporter=484 真实直连 + 物化，日期 2000–2025，被 GAP3 维度卡（`extractTradeByDimension`，`country-aggregator.ts:478`）与跨源 Comtrade by_partner 消费。
- 贸易伙伴图（`extractTradePartners` case 'mexico'）真实。

### 🔴 结构性不可更新项

**B. `mexico_slaughter`（屠宰量 / 分州 / 品类）完全卡死**

- 实测 DB：`mexico_slaughter` 仅 96 行**种子/占位数据**（date 2018-01 ~ 2025-12，唯一 `state='National'`、`category='All'`，无 `source` 列）。
- Schema 不匹配导致真实抓取必败：`local_slaughter.py:258-259,266` 的 INSERT 与 `ON CONFLICT` 都包含 `source` 列，但现存表**没有 `source` 列** → 一旦 SIAP 下载到真实 CSV，`sqlite3.OperationalError` 被 `:278-280` `except` 吞掉 → `errors+=1` → 采集判失败。即：在现有表结构下，墨西哥屠宰数据**永远无法被当前 collector 刷新**，除非先做 schema 迁移补 `source` 列。
- 无可用真实源：`MEXICO_SIAP_DATA_URL` 在 `.env` / `.env.example` / `.env.local` 中**均未配置**；适配器候选 URL 是 SIAP 的 HTML 索引页，`local_slaughter.py:187-226` 显式跳过 HTML → 返回 0 行（按红线如实报失败，不臆造）。
- 结果：下列前端字段**永久停留在种子态 / 单一桶**：
  - 屠宰量（`extractSlaughterProduction` case 'mexico'，`extractors-core.ts:601`）
  - 各州屠宰量（`CountryUpstreamSection.vue` 标题「墨西哥各州屠宰量」，标签 `source:'SENASICA'`）→ 仅 National 一个桶
  - 屠宰品类分布（`CountryMidstreamSection.vue` 标题「墨西哥屠宰品类分布」）→ 仅 All 一个桶

**C. 存栏（inventory）永远为空**

- 前端有存栏图，且 `COUNTRY_META_MAP.mexico` 标 `inventory` 来源 FAOSTAT；但 `extractSlaughterProduction` case 'mexico'（`extractors-core.ts:607`）**硬编码 `inventory: 0`**，且无任何 mexico inventory 表/collector。后端从不提供墨西哥存栏。

**D. 误导标签（SENASICA / FAOSTAT 均不实）**

- 屠宰相关图表标注 `source:'SENASICA'`，但底层是 FAOSTAT 风格种子占位数据（既非 SENASICA、也非分州）。`COUNTRY_META_MAP.mexico` 又标 slaughter 来源 FAOSTAT，而 FAOSTAT collector 早已移除对 `mexico_slaughter` 的写入（`fao_collector.py` 注释）。两种标签互相矛盾且与现实不符。

**E. 静默陈旧（掩盖 bug）**

- `MexicoCollector._fetch_external` 中 SIAP 抓取返回 0 行（HTML 跳过，errors=0）但 Comtrade 出口成功 → `evaluate_fetch_success` 整体判 `success=True`。结果：控制台显示「墨西哥采集成功」，但 `mexico_slaughter` 始终停在 96 行种子、永不被刷新，用户侧难察觉。

**F. 游离空库**

- `data/app/cattle_mexico.db` 为空库（无任何表），若任何路径把 mexico 解析到 app 目录而非 `data/cattle_global/`，将返回空数据。建议清理或明确归属。

---

## 三、修复优先级建议

| 优先级 | 项 | 动作 |
| --- | --- | --- |
| P0 | 墨西哥 `mexico_slaughter` schema 缺 `source` 列 | 补列迁移；并接入真实 SIAP/SENASICA URL 或明确标记为「占位/无真实源」 |
| P0 | 墨西哥 SENASICA/FAOSTAT 误导标签 | 修正前端 source 标注，避免误导 |
| P0 | 墨西哥 inventory 硬编码 0 | 移除或接真实存栏源 |
| P1 | 欧盟 `comext_beef_trade` 食品≠牛肉 | 更正标签或换源 |
| P1 | 墨西哥「0 行屠宰但出口成功」静默成功 | crawler 对子任务失败给明确告警 |
| P2 | EU/MX 孤儿表 | 前端补展示或 catalog 标记 DISCONTINUED |
| P2 | `data/app/cattle_mexico.db` 空库 | 清理 |

---

## 附：验证用的实测命令与结果

- `cattle_europe.db` 表清单（18 张，含 `comext_beef_trade`）：`product` 唯一值 = `Food, drinks and tobacco`（7,968 行）；`euro_meat_balance` 4,275 行。
- `cattle_mexico.db`：`mexico_slaughter` 96 行（2018-01 ~ 2025-12，无 `source` 列）；`mexico_exports` 69 行（2000 ~ 2025）。
- `MEXICO_SIAP_DATA_URL`：全 `.env*` 无匹配。
- `local_slaughter.py:258,266`：INSERT/conflict 含 `source` 列，与现存表结构冲突。

---

## 修复状态（2026-09-08，已实施）

| 项 | 修复动作 | 文件 |
| --- | --- | --- |
| GAP-A `mexico_slaughter` 缺 `source` 列 | DB 备份后 `ALTER TABLE ... ADD COLUMN source TEXT NOT NULL DEFAULT 'FAOSTAT'`（备份 `data/cattle_global/cattle_mexico.db.bak_pre-source-col-20260908`）；验证带 source 的 INSERT 不再报错 | live DB + `mexico_senasica.py` DDL 本就含 source |
| 墨西哥屠宰/分州/品类误导标签 SENASICA | 改为 `占位数据（无真实源）`；标题「各州屠宰量」→「屠宰量（全国）」、「品类分布」→「屠宰量（汇总）」 | `CountryUpstreamSection.vue:636,653`、`CountryMidstreamSection.vue:359,392` |
| 墨西哥 meta 误标 FAOSTAT | slaughter/inventory/production source → `占位数据` | `fetcher.ts:364-367` |
| 墨西哥 exports 误标 SENASICA（实为 Comtrade） | source → `UN Comtrade` | `trade-dimension-meta.ts:51` |
| 墨西哥 inventory 硬编码 0（误导） | `inventory: NaN`；`use-inventory-charts` 仅在存在有限值时展示，避免假 0 线 | `extractors-core.ts:607`、`use-inventory-charts.ts:27,36` |
| 墨西哥「屠宰 0 行但出口成功」静默成功 | 共享基类在 `l_ins==0` 时显式 `logger.warning` 告警 | `country_adapter_base.py` |
| EU `comext_beef_trade` 实为食品贸易却标「牛肉」 | 标题「EU 牛肉出口按 HS6 产品」→「EU 食品出口按产品」；source 注明「SITC 食品大类，原 HS6 牛肉数据集 DS-045409 已废弃」 | `CountryTradeSection.vue:85,205,538,545,82注释` |
| EU 孤儿表 `euro_meat_balance` 接入前端展示 | 新增 `extractEuroMeatBalance`（筛选 B1000×SLAUGHT）→ EU27 屠宰趋势面积图 + 各成员国 Top15 柱状图；source 如实标注「肉类平衡表，实测仅含 SLAUGHT 屠宰分量」 | `extractors-extended.ts`(extractEuroMeatBalance + `EuroMeatBalanceResult` 迁至 `types/cattle-global/country.ts`)、`country-aggregator.ts:431`(wiring)、`CountryMidstreamSection.vue:238-310`(2 卡片，插入 eu3 之后) |
| 墨西哥真实 SIAP/SENASICA 数据源接入 | `local_slaughter.py` 新增本地文件/目录读取（`MEXICO_SIAP_DATA_URL` 单文件 / `MEXICO_SIAP_DATA_DIR` 目录），source 标记 `'SIAP'`；另修 2 真 bug：`_parse_date` 月份坍缩（"2025-02"→全 1 月）、XLSX Windows 文件锁（未 close 即 unlink 抛 PermissionError） | `local_slaughter.py`、`mexico_senasica.py`(docstring+cleanup)、`test_mexico_senasica_local_ingestion.py`(4 例) |
| 清理游离空库 `data/app/cattle_mexico.db` | 0 字节空库、全树 grep 无 `data/app/` 引用（真库为 `data/cattle_global/cattle_mexico.db`）→ 备份至 `Desktop/workspace_cleanup_20260908/cattle_mexico.db.bak_20260908` 后删除，符合删除铁律 | 仅删该文件，其余 `data/app/` DB 未动 |

## 修复状态（2026-09-08 续：指令①「单源」+ 全量收尾）

用户两条指令：① 任何字段只能来自单一数据源，禁止混源；② 把 A–E 全部修掉。

| 项 | 修复动作 | 文件 |
| --- | --- | --- |
| **指令①：mexico_slaughter 防混源** | 真实 SIAP 入库（`l_ins>0`）后，调用 `_purge_non_source_rows` 清除本表所有非本源行（如 FAOSTAT 占位种子），保证该字段只反映单一数据源；新增回归测试 | `country_adapter_base.py`（`_purge_non_source_rows` + `fetch()` 中调用）、`test_mexico_senasica_local_ingestion.py`(`test_real_ingest_purges_placeholder_seed`) |
| **C 诚实化（EU comext 单源）** | 字段/函数/类型重命名 `comextTrade→comextFoodTrade`、`extractComextTrade→extractComextFoodTrade`、`ComextTradeItem→ComextFoodTradeItem`；图表与 `comextMeta.source` 注明「SITC 食品大类，原 HS6 牛肉数据集 DS-045409 已废弃」；该字段本就是单一 comext 食品源，未混源 | `country.ts`、`extractors-extended.ts`、`country-aggregator.ts`、`CountryTradeSection.vue`、测试 mock |
| **B/D 墨西哥/巴拉圭 inventory 诚实空态** | 巴拉圭 `inventory` 硬编码 `0`→`NaN`（与墨西哥一致），由 `use-inventory-charts` 过滤，不展示误导 0 线；墨西哥此前已 NaN | `extractors-core.ts` paraguay case |
| **E 预存 vitest 失败** | ① `dashboard-loaders` 陈旧 `toHaveLength(18)`→`17`（实际注册 17 个 tab，测试自身 `expected` 列表亦 17）；② `gap-extractors` 日本贸易元数据 `table` 由不存在的 `japan_imports` 改为真实 `japan_estat_trade`（204 行，列 partner/product/value_usd），维度列 `origin→partner`、币种 USD、source e-Stat | `dashboard-loaders.test.ts`、`trade-dimension-meta.ts` |
| **C 真实牛肉贸易源（独立单源）** | 新增独立字段 `euroBeefTrade` → 新表 `euro_beef_trade`，由 `fetch_eurostat_comext_beef` 从 **Comext 专用端点**（`/api/comext/dissemination`）拉 `DS-045409` 按牛肉章编码（0201/0202/0206/1502）过滤、仅保留货币价值行，**绝不降级到 SITC 食品大类**；与 `comextFoodTrade`（食品）物理隔离，恪守指令①不混源 | `eurostat_comext.py`(新增 `fetch_eurostat_comext_beef`/`_decode_and_accumulate`/`_is_beef_chapter` + COMEXT 端点 + 牛肉章过滤)、`europe_collector.py`(注册 `euro_beef_trade` + 调用)、`_base_repositories.py`(europe.tables 暴露)、`adapters/__init__.py`(导出)、`country.ts`(`EuroBeefTradeItem` + `extended.euroBeefTrade`)、`extractors-extended.ts`(`extractEuroBeefTrade`)、`country-aggregator.ts`(接线)、`CountryTradeSection.vue`(独立卡片 + `euroBeefMeta`)、`test_eurostat_comext_beef.py`(3 例：仅留牛肉/404 诚实空/单源不混食品) |

> 勘误（2026-09-08 联网真跑后确认）：① 粒度实为 **HS4 章**（0201/0202/0206/1502，原写为「CN8」不严谨）；② 计量维度名是 `indicators`（VALUE_IN_EUROS…），非 `unit`；③ `EU27_2020` 聚合 reporter 返回空值，须逐 27 成员国拉取再汇总；④ `*` 通配符不被支持。详见下方「C 真实牛肉贸易源 —— 已于 2026-09-08 联网真跑闭环 ✅」段。

**验证（本续作）**：backend `ruff format/check` 通过；`pytest test_mexico_senasica_local_ingestion.py` **5/5**（含新 purge 测试）；frontend `vue-tsc --noEmit` 全量 0 错误；`npx vitest run src/views/market-analysis/cattle-global src/utils/cattle-global` **496/496 通过**（含此前 3 个预存失败 + country-aggregator mock 补 `extractEuroMeatBalance`）。本次 C 真实牛肉字段新增 `test_eurostat_comext_beef.py` **3/3**（仅留牛肉 CN8 / 404 诚实空 / 单源不混食品），`ruff` 干净；`eurostat_comext.py` 同时清理了 2 处预存未用变量（`indic_cats`/`sitc_cats`）；C 全链路（adapter→collector→repository→前端类型/提取器/聚合/卡片）已贯通，`vue-tsc` 0 错误，cattle-global 全量 vitest **496/496** 通过。

**C 真实牛肉贸易源 —— 已于 2026-09-08 联网真跑闭环 ✅**

沙箱连通性恢复后，执行了真实端到端拉取（不再依赖模拟响应）：

```
fetch_eurostat_comext_beef(full_refresh=True)
RESULT: {'inserted': 24, 'skipped': 0, 'errors': 0}   elapsed≈387s
euro_beef_trade rows: 24   years=['2023','2024','2025']
comext_beef_trade (食品表) rows still: 7968   # 单源守住，未混
sample: ('0201','2','2023','12546.06','百万 EUR','EU27','WORLD')  # 出口
```

- 维度：4 章（0201/0202/0206/1502）× 进口(1)/出口(2) × 2023/2024/2025 = 24 行，单位 `百万 EUR`，reporter `EU27`，partner `WORLD`。
- 单源校验通过：`euro_beef_trade`（真实牛肉）与 `comext_beef_trade`（SITC 食品）物理隔离，7968 行食品数据完全未动。

**真跑中纠正的 3 处与原实现假设相悖的 API 事实**（已在 `eurostat_comext.py` 重写 Beef 段落落实）：

1. **计量维度名不是 `unit`，是 `indicators`**：`VALUE_IN_EUROS` / `QUANTITY_IN_100KG` / `SUPPLEMENTARY_QUANTITY`；原实现按 `unit` 解析会全量落空。
2. **`*` 通配符不被支持**：`product=0201*` 返回 0 行；必须用精确的 4 位章编码（0201/0202/0206/1502），这些章编码本身即官方预聚合粒度，有效。
3. **`EU27_2020` 聚合 reporter 返回空值**：必须逐成员国（27 国）reporter × partner=WORLD 拉取再汇总为 EU27；原实现直接请求 `EU27_2020` 会拿到空表。

- 附加约束（同样在真跑中发现并修复）：仅 `freq=M` 有数据（`freq=A` 空）；最新月份因发布滞后为空 → 只保留完整（≥12 月）年份；请求体积超限（HTTP 413）→ 拆为「逐 reporter × 逐 chapter」请求；连通性间歇（HTTP=000→200→000）→ 最大 4 次重试 + 0.3s 礼貌延迟。

**前端卡片对齐修复（否则已入库数据仍渲染不出）**：`CountryTradeSection.vue:563` 的 `euroBeefExportByProductOption` 过滤器原为 `d.unit === 'EUR'`，而 extractor 实际返回 `百万 EUR` → 卡片永远过滤为空。已改为 `d.unit === '百万 EUR'`，并将图表/元信息 `source` 文案精确为「DS-045409 HS4 章 0201/0202/0206/1502（27 成员国汇总为 EU27，独立单源）」。

**前端数值双重除法 bug 修复（同次发现）**：`comextExportByProductOption`（food，line 541）与 `euroBeefExportByProductOption`（beef，line 576）两处 `categories[...] += d.value / 1_000_000`，但 `comext_beef_trade`(unit=VALUE_IN_EUROS，库存值已是百万 EUR 级：克罗地亚→EU 单流 999.9=约 10 亿 EUR) 与 `euro_beef_trade`(unit=百万 EUR，库存值已除 1e6：2025 出口 17072.86=约 17 bn EUR) **两表 value 列均为百万 EUR**。再除 1e6 会让图表量级缩水 1e6（beef 此前被上面的 unit 过滤器错配掩盖未暴露；food 为一直存在的量级 bug，显示 ~0.001 百万 EUR）。已改为 `+= d.value` 直接绘制，unit 标注「百万 EUR」一致。

**验证（本次真跑后）**：`vue-tsc --noEmit` 全量 0 错误；`npx vitest run src/utils/cattle-global` **264/264 通过**（含 `test_eurostat_comext_beef.py` **3/3** pytest：仅留牛肉章 / 404 诚实空 / 单源不混食品）；DB 实测 `euro_beef_trade` 24 行、`comext_beef_trade` 7968 行（单源未动）。

**后续优化 —— 改为"真·增量拉取"（2026-09-08 用户令"只增量拉取，避免资源过度消耗"）**：原实现"增量"是 `fetch_state.completed=1` 永久跳过（永不更新），`full_refresh=True` 则 DROP+重拉 27×4×60 月（≈108 请求/约 387s），两端皆非真增量。已重构 `eurostat_comext.py:fetch_eurostat_comext_beef`：

- 读已入库完整年，按需计算 `lastTimePeriod`：首拉/全量=60；增量窗口 `min(60, max(24, (gap+1)*12))` 仅覆盖缺失年。
- 增量（`full_refresh=False`，一键更新默认）当 `max_year >= current_year-1` → **零触网跳过**；否则仅 INSERT 新完整年（`if not full_refresh and int(year) in existing_years: continue`）。
- `full_refresh=True`：`DELETE` 全部行（不再 DROP 表）后重拉重写。
- 效率/幂等：整段复用单一 `aiohttp.ClientSession`；`_ensure_beef_table` 增 `UNIQUE INDEX uq_euro_beef(product,flow,time,reporter,partner)` 防重复写。
- **API 实测佐证请求数无法再压缩**：逗号分隔 `product`/`reporter` 与聚合 reporter `EU27/EU28/EU/EU2020` 在本数据集均返回 0 观测（同 `EU27_2020` 空），故保留 27 成员国×4 章逐请求；增量价值靠"跳过已完整年"实现。效果：2023–2025 入库后，2026 内点"一键更新"零触网，约 2027（2026 成完整年）才再拉一次。
- 新增测试 `test_beef_incremental_skip_when_latest_year` / `test_beef_incremental_inserts_only_new_year`；`ruff format/check` 通过；`test_eurostat_comext_beef.py` **5/5 passed**（171s）。

**仍未闭环（外部依赖 / 独立新功能，未臆造数据）**：

- **A 真实数据**：墨西哥 SIAP 真实源接入的代码路径已完整（本地文件 `MEXICO_SIAP_DATA_URL`/`MEXICO_SIAP_DATA_DIR`），但沙箱与官方均无常驻 REST API，需用户手动下载官方 Excel/CSV 投放并触发 `fetch mexico` 才产出真实数据；dropped 后单源保证已生效。
- ~~C 真实牛肉贸易源~~ **已闭环（见上）**：联网真跑完成，24 行真实牛肉贸易入库，单源守住。
- paraguay/墨西哥 inventory 无真实源，保持诚实空态（NaN），未接兜底。

**验证**：backend `ruff format/check` + `py_compile` 通过；新增 `test_mexico_senasica_local_ingestion.py` 4/4 passed；frontend `vue-tsc --noEmit` 全量 0 错误（含本次 EU 卡片与类型修正）；DB 迁移后 source 列 INSERT 兼容性 OK。

**未改（按范围/风险，剩余）**：

- EU/MX 猪羊类孤儿表（`euro_pig_herds` / `agridata_pigmeat_prices` / `agridata_sheep_prices`）→ 按「不要猪羊」政策持续跳过，不展示、不接 extractor（与既有 `SKIP_TABLES` / 注释一致）。
- 墨西哥**真实 SIAP/SENASICA 数据源**为外部依赖：代码层已无阻断，提供本地文件投放机制（`MEXICO_SIAP_DATA_URL` 单文件 / `MEXICO_SIAP_DATA_DIR` 目录）。用户需手动下载官方 Excel/CSV 并配置 env 后跑 `fetch mexico`，屠宰表即真实更新（source='SIAP'）。沙箱实测 SIAP/SENASICA 无公开 REST API（SSL/502），故走本地文件是最可行路径。
- paraguay 同有 `inventory: 0` 占位模式（不在 EU/MX 审计范围），建议后续一并处理。
