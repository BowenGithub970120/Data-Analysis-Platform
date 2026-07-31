# Global Cattle 端到端链路独立排查报告

**排查时间**: 2026-07-31 13:01–13:25  
**项目地址**: `C:\Users\Scarcity\Desktop\Data-analysis`  
**排查方式**: 从爬虫控制台 UI → API → 后端 Collector → DB 写入 → 前端查询 → 图表展示，逐层追踪代码和数据库实际状态，不依赖任何既有审计结论。

---

## 一、链路架构总览

```
┌──────────────────────────────────────────────────────────────────────┐
│  爬虫控制台 (CattleGlobalPanel.vue)                                  │
│  ├── CATTLE_GLOBAL_CARDS (62 个脚本卡片定义)                          │
│  ├── DDD 模式: startCGDDDFetch(source) / fetchAll                    │
│  └── 旧模式兼容层: startCattleGlobalScript → DDD API 包装             │
│         │                                                             │
│         ▼                                                             │
│  HTTP/WebSocket                                                      │
│  POST /api/v1/cattle-global/fetch/{source}                           │
│  POST /api/v1/cattle-global/fetch-all                                │
│  WS   /api/v1/cattle-global/ws/progress                              │
│         │                                                             │
│         ▼                                                             │
│  后端 FastAPI Router (router.py)                                     │
│  ├── FetchSourceHandler → CattleGlobalDomainService                  │
│  ├── FetchAllHandler → JobManager (fire-and-forget)                  │
│  └── asyncio.create_task → _fetch_single_background()                │
│         │                                                             │
│         ▼                                                             │
│  Collector (base_collector.py)                                       │
│  ├── collect() → _fetch_external() → 子类实现 API 调用               │
│  ├── _collect_table() → 验证源 DB 表存在 → 数据清洗 → 更新 checkpoint │
│  └── 写入: sqlite3 直连源 DB (不再写 unified.db)                     │
│         │                                                             │
│         ▼                                                             │
│  SQLite 数据库 (data/cattle_global/)                                 │
│  ├── 19 个 .db 文件 (不含 _tmp_)                                     │
│  └── 287 张表 (含系统表)                                              │
│         │                                                             │
│         ▼                                                             │
│  查询 API                                                             │
│  GET /api/v1/cattle-global/data/{source}/{table}                     │
│  ├── QueryDataHandler → CattleGlobalDomainService                    │
│  └── SqlDataQueryRepository → _get_source_db_path() → sqlite3 直连   │
│         │                                                             │
│         ▼                                                             │
│  前端 fetcher.ts                                                     │
│  ├── fetchCountryTables(countryId, dateRange)                        │
│  │   ├── getSourceTables(COUNTRY_DB_MAP[countryId])                  │
│  │   ├── fetchAllPages(source, table, ...) → getTableData()          │
│  │   └── 返回 { data: Record<string, any[]>, warnings }              │
│  ├── fetchCrossSourceData(countryId)                                 │
│  │   └── CROSS_SOURCE_FILTERS → 跨国源按 reporter_name 过滤          │
│  └── fetchMLATables() → mla__ 前缀存入 result                        │
│         │                                                             │
│         ▼                                                             │
│  Extractor (extractors-core.ts / extractors-extended.ts)             │
│  ├── tbl(tables, 'table_name') → 取数据                              │
│  └── 加工为图表所需格式                                               │
│         │                                                             │
│         ▼                                                             │
│  Aggregator (country-aggregator.ts 等)                               │
│  ├── aggregateCountryData(countryId, start, end)                     │
│  ├── aggregateBrazilData() / loadArgentinaDataViaAggregator()        │
│  └── 返回 DashboardData                                              │
│         │                                                             │
│         ▼                                                             │
│  Pinia Store (cattle-global.ts)                                      │
│  ├── dashboard-loaders.ts 注册 18 个 tab loader                      │
│  ├── loadTabData(tab) → loader(dateStart, dateEnd)                   │
│  └── 5 分钟 TTL 缓存                                                  │
│         │                                                             │
│         ▼                                                             │
│  DashboardForTab.vue → 路由到具体 Dashboard 组件                     │
│  ├── BrazilDashboard / ArgentinaDashboard                           │
│  ├── USADashboard / CountryDashboard (10 国通用)                     │
│  └── ClimateDashboard / GlobalDashboard / PastureDashboard          │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 二、逐层排查结果

### 2.1 爬虫控制台 UI 层 ✅ 正常

**文件**: `src/views/system/crawler-console/CattleGlobalPanel.vue`

- 4 个分组：核心数据(19) / 气候数据(12) / 批量导入(8) / 海运运价(11) = **62 个脚本卡片**
- 双模式支持：DDD 模式 (`isCGDDDMode()`) 和旧模式兼容层
- DDD 模式下调用 `startCGDDDFetch(source)` / `startCGDDDFetchAll()`
- 旧模式下通过 `SCRIPT_KEY_TO_SOURCE` 映射表转发到 DDD API（兼容层注释明确标注 `@deprecated`）
- WebSocket 进度推送 + 30s 兜底超时 + HTTP 轮询回退机制
- `usda_psd` 走独立路径 (`triggerUsdaPsdPull`)，不经 DDD

**脚本卡片配置**: `CATTLE_GLOBAL_CARDS` 定义了 62 个卡片，每个包含 `key`, `displayName`, `scriptName`, `targetDb`, `group`, `badges`, `order`。

### 2.2 API 层 ✅ 正常

**前端 API**: `src/api/system/cattle-global-ddd.ts`
- 路由前缀: `/api/v1/cattle-global`
- 函数: `fetchCGDDDSources()`, `startCGDDDFetch(source)`, `startCGDDDFetchAll()`, `stopCGDDDFetch(source)`, `getFetchAllStatus(jobId)`, `createCGProgressWS()`
- 使用 `authFetch` 自动携带 JWT

**后端 API**: `backend/src/apps/crawler/cattle_global/api/router.py`
- 所有端点已实现，认证通过 `Depends(get_current_user)`
- `fetch_source` → fire-and-forget 模式，立即返回 `jobId`，后台 `asyncio.create_task` 执行
- `fetch-all` → `FetchAllHandler` 处理，同一时间只允许一个 job
- WebSocket `/ws/progress` → 60s 心跳 + token 验证
- 查询端点 `/data/{source}/{table}` 支持 `page`, `page_size`, `filter_column/filter_value`, `date_start/date_end`

### 2.3 后端 Collector 层 ✅ 正常

**文件**: `backend/.../infrastructure/base_collector.py`

- `COLLECTOR_REGISTRY` 注册了 **44 个采集器**（含 `japan_estat`）
- 采集流程：
  1. `_fetch_external()` — 子类实现，从外部 API/CSV/网页拉取数据写入源 DB
  2. `_collect_table()` — 验证源 DB 表存在 → 数据清洗 → 更新 checkpoint
  3. 600s 超时保护
- **关键设计**: 数据不再写 unified.db，直接保留在源 DB，API 通过 `sqlite3` 直连查询
- 数据清洗在 `_collect_table` 事务中执行，与 checkpoint 更新保持原子性
- 清洗规则定义在 `infrastructure/shared/data_cleaner.py`，从 `CLEANING_RULES` 匹配 `(source_name, table_name)`

### 2.4 数据库层 ✅ 正常（19 个 DB 文件）

**目录**: `data/cattle_global/`

| 数据库文件 | 大小 | 表数 | 总行数 |
|-----------|------|------|--------|
| cattle_fao.db | 593 MB | — | 75,509+ |
| cattle_mla.db | 904 MB | 26 | — |
| cattle_europe.db | 246 MB | 10 | — |
| cattle_usa.db | 195 MB | — | — |
| cattle_argentina.db | 68 MB | — | — |
| cattle_climate.db | 48 MB | — | — |
| cattle_brazil.db | 39 MB | — | — |
| cattle_uk.db | 19 MB | 5 | 134,898 |
| cattle_canada.db | 10 MB | — | — |
| cattle_uruguay.db | 9 MB | — | — |
| cattle_new_zealand.db | 6 MB | — | — |
| cattle_comtrade.db | 4 MB | — | — |
| cattle_japan.db | 1.2 MB | 8 | 5,828 |
| cattle_australia.db | 11 MB | — | — |
| cattle_korea.db | 41 KB | 3 | 203 |
| cattle_mexico.db | 41 KB | 3 | 201 |
| cattle_paraguay.db | 45 KB | 3 | 201 |
| cattle_south_africa.db | 41 KB | 3 | 203 |
| cattle_global.db | 213 KB | 5 | 1,604 |

**后端 DB_PATHS 映射** (`config.py`): 44 个 source → 19 个 DB 文件，映射完整。

### 2.5 查询链路 ✅ 正常

**后端查询**: `SqlDataQueryRepository` (`_base_repositories.py`)
- `_get_source_db_path(source_name)` → `settings.DB_PATHS.get(source_name)` → sqlite3 直连
- 源名白名单验证 (`_ALLOWED_SOURCES`) 防止路径穿越
- 表名安全验证 (`_safe_table_name`) 防 SQL 注入

**前端查询**: `src/api/market/cattle-global.ts`
- `getSourceTables(source)` → `GET /sources/{source}` → 返回表列表
- `getTableData(source, table, page, pageSize, filter, dateRange)` → 并行获取 Schema + 数据
- `fetchAllPages(source, table, maxPages, filter, pageSizeOverride, dateRange)` → 自动分页拉取
  - 跨国源带 filter: 单页 10000 行
  - 本国表: pageSizeOverride=10000 单页拿全
  - 小表: 4×500=2000 分页

### 2.6 前端数据聚合层 ✅ 正常

**fetcher.ts**: 
- `fetchCountryTables(countryId, dateRange)` → 加载本国表 + 跨国源过滤数据
- `fetchCrossSourceData(countryId)` → 按 `CROSS_SOURCE_FILTERS` 过滤 COMTRADE/FAO 数据
- MLA 表通过 `mla__` 前缀存入 result 对象
- `SKIP_TABLES` 过滤 35 个无效表（标签表/字典/遗留/空表/非牛类）

**Store**: `cattle-global.ts`
- 18 个 tab loader 注册（14 国家 + climate + global + pasture + shipping）
- 5 分钟 TTL 缓存
- `DashboardForTab.vue` 路由到 8 种 Dashboard 组件

---

## 三、发现的问题

### 问题 1: CATTLE_GLOBAL_CARDS.targetDb 与后端 DB_PATHS 存在 15 处不一致

**严重程度**: 低（不影响运行时），但影响维护者认知

CATTLE_GLOBAL_CARDS 中的 `targetDb` 字段是纯展示用途的静态标注，不参与运行时逻辑。但它与后端 `DB_PATHS` 的实际映射有 15 处不一致：

| 脚本 Key | 卡片标注 targetDb | 后端实际 DB_PATHS | 说明 |
|----------|------------------|------------------|------|
| `mexico` | cattle_global.db | cattle_mexico.db | 卡片标注错误，实际写入独立 DB |
| `paraguay` | cattle_global.db | cattle_paraguay.db | 同上 |
| `japan` | cattle_global.db | cattle_japan.db | 同上 |
| `korea` | cattle_global.db | cattle_korea.db | 同上 |
| `south_africa` | cattle_global.db | cattle_south_africa.db | 同上 |
| `uk` | cattle_global.db | cattle_uk.db | 同上 |
| `mla` | cattle_australia.db | cattle_mla.db | 卡片标注错误，MLA 有独立 904MB DB |
| `fas_gats` | cattle_global.db | cattle_usa.db | 卡片标注错误 |
| `wb_pink_sheet` | cattle_global.db | cattle_climate.db | 卡片标注错误 |
| `drought` | cattle_climate.db | 无独立映射 | drought → climate 映射，卡片标注正确但 DB_PATHS 无 'drought' 键 |
| `spei` | cattle_climate.db | 无独立映射 | 同上 |
| `agro_climate` | cattle_climate.db | 无独立映射 | 同上 |
| `state_climate` | cattle_climate.db | 无独立映射 | 同上 |
| `nass` | cattle_usa.db | 无独立映射 | nass → usa 映射，DB_PATHS 无 'nass' 键 |
| `usda_psd` | global_psd.db | 无独立映射 | 独立路径 `data/app/global_psd.db`，不在 cattle_global 目录 |

**原因分析**: 前端 `SCRIPT_KEY_TO_SOURCE` 映射表将 `drought`/`spei`/`agro_climate`/`state_climate` 全部映射到 `climate`，`nass` 映射到 `usa`。后端 `DB_PATHS` 只有 `climate` 和 `usa` 这两个键，没有子脚本独立键。卡片标注的 targetDb 是正确的（最终确实写入 cattle_climate.db / cattle_usa.db），但与 DB_PATHS 字典的 key 不直接对应。

对于 `mexico`/`paraguay`/`japan`/`korea`/`south_africa`/`uk` 这 6 个国家，卡片标注为 `cattle_global.db` 是历史遗留——早期这些国家数据确实写入 cattle_global.db，后来后端创建了独立 DB，但卡片标注未更新。

### 问题 2: `euro_price_idx` 和 `comext_beef_trade` 表在 cattle_europe.db 中不存在

**严重程度**: 中（前端有空值保护，但数据缺失）

前端 `extractors-core.ts` 中 `extractEuroPriceIndex()` 和 `extractComextTrade()` 引用了这两张表。cattle_europe.db 的 10 张表中不包含它们：
- `agridata_beef_prices` (0 行)
- `agridata_cereal_prices` (0 行)
- `agridata_dairy_prices` (0 行)
- `agridata_raw_milk_prices` (0 行)
- `euro_cattle_herds_v2` (38,655 行)
- `euro_meat_prod` (514,800 行)
- `euro_milk` (18,840 行)
- `euro_pig_herds` (34,339 行)
- `euro_slaughter` (88,999 行)
- `fetch_state` (9 行)

前端代码有 `if (!table?.length) return []` 空值保护，运行时不会报错，但欧洲价格指数和欧盟牛肉贸易图表将为空白。

### 问题 3: cattle_global.db 内容与预期不符

**严重程度**: 低

cattle_global.db 仅 213KB，包含 5 张表：
- `fas_gats_beef_trade`: 112 行
- `imf_weo`: 480 行
- `oecd_meat_consumption`: 240 行
- `wb_pink_sheet`: 768 行
- `sqlite_sequence`: 4 行

卡片标注 6 个国家 (`mexico`/`paraguay`/`japan`/`korea`/`south_africa`/`uk`) 的 targetDb 为 cattle_global.db，但实际这些国家有独立的 DB 文件。cattle_global.db 中没有这些国家的数据表。

### 问题 4: 4 张 agridata 表全为 0 行

**严重程度**: 中

cattle_europe.db 中有 4 张 agridata 开头的表全为 0 行：
- `agridata_beef_prices`: 0 行
- `agridata_cereal_prices`: 0 行
- `agridata_dairy_prices`: 0 行
- `agridata_raw_milk_prices`: 0 行

爬虫控制台中有 `agridata` 脚本卡片（标注 "EU API, 限流429"），说明采集器已配置但可能因 API 限流未成功获取数据。

### 问题 5: japan_estat 部分表有数据但被注释为"回退设计"

**严重程度**: 低

cattle_japan.db 中 `japan_estat_slaughter` 有 5,616 行数据，`japan_estat_trade` 有 6 行。前端代码中 `extractSlaughterProduction()` 会优先使用 e-Stat 数据（如果 `estat.length > 0`），而非总是回退到 `japan_production`。

### 问题 6: `global_psd.db` 不在 cattle_global 目录

**严重程度**: 低

`usda_psd` 脚本的 targetDb 标注为 `global_psd.db`，实际文件位于 `data/app/global_psd.db`（901KB），不在 `data/cattle_global/` 目录。这是独立管理路径，但需要确认后端 `GlobalPsdRepository` 是否正确指向该路径。

---

## 四、链路完整性评估

| 链路环节 | 状态 | 说明 |
|----------|------|------|
| 爬虫控制台 UI → API 调用 | ✅ | 62 个卡片，DDD 模式 + 旧模式兼容层 |
| API → 后端 Collector | ✅ | fire-and-forget + WebSocket 进度推送 |
| Collector → 外部数据源 | ✅ | 44 个采集器，600s 超时保护 |
| 外部数据 → 源 DB 写入 | ✅ | sqlite3 直连，数据清洗原子性 |
| 源 DB → 查询 API | ✅ | sqlite3 直连，白名单 + SQL 注入防护 |
| 查询 API → 前端 fetcher | ✅ | 分页 + 跨国源过滤 + 日期范围 |
| fetcher → Extractor | ✅ | tbl() 引用 + SKIP_TABLES 过滤 |
| Extractor → Aggregator | ✅ | 18 个 tab loader 注册 |
| Aggregator → Store → Dashboard | ✅ | 5 分钟 TTL 缓存 + 8 种 Dashboard 组件 |
| Dashboard → 图表渲染 | ✅ | 组件路由完整 |

**总体结论**: 端到端链路完整，从爬虫控制台触发采集到前端图表展示的全链路代码闭环。主要问题集中在数据层面（部分表缺失或空表），不影响链路本身的完整性。

---

## 五、建议修复项

| 优先级 | 问题 | 建议 |
|--------|------|------|
| P2 | 6 国卡片 targetDb 标注错误 | 更新 CATTLE_GLOBAL_CARDS 中 mexico/paraguay/japan/korea/south_africa/uk 的 targetDb |
| P2 | mla 卡片 targetDb 标注错误 | 更新为 cattle_mla.db |
| P2 | fas_gats/wb_pink_sheet 卡片标注错误 | 更新为 cattle_usa.db / cattle_climate.db |
| P1 | euro_price_idx / comext_beef_trade 表缺失 | 确认后端 adapter 是否有建表逻辑，或在前端标注为"待采集" |
| P1 | 4 张 agridata 表为 0 行 | 检查 agridata 采集器是否因 API 限流失败 |
| P3 | japan_estat 回退描述不准确 | 更新代码注释，说明 e-Stat 部分表已有数据 |
