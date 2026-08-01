# Cattle Global 板块端到端链路审计报告

**审计日期**: 2026-08-01  
**审计时间**: 12:24 ~ 12:40 GMT+8  
**项目路径**: `C:\Users\Scarcity\Desktop\Data-analysis`  
**审计模式**: 只读代码审计，未修改任何文件  
**审计方法**: 5 个子任务并行追踪 + 综合汇总，所有结论基于代码实读

---

## 目录

1. [链路全景图](#1-链路全景图)
2. [第一段：爬虫控制台菜单（前端入口）](#2-第一段爬虫控制台菜单前端入口)
3. [第二段：前端 API 层（HTTP 调用）](#3-第二段前端-api-层http-调用)
4. [第三段：后端路由层（FastAPI 端点）](#4-第三段后端路由层fastapi-端点)
5. [第四段：应用层（Commands / Handlers / JobManager）](#5-第四段应用层commands--handlers--jobmanager)
6. [第五段：采集器层（Collectors）](#6-第五段采集器层collectors)
7. [第六段：适配器层（Adapters）](#7-第六段适配器层adapters)
8. [第七段：数据库写入层](#8-第七段数据库写入层)
9. [第八段：后端查询 API 层（前端读取数据的端点）](#9-第八段后端查询-api-层前端读取数据的端点)
10. [第九段：前端展示层](#10-第九段前端展示层)
11. [数据库文件清单](#11-数据库文件清单)
12. [问题与偏差](#12-问题与偏差)

---

## 1. 链路全景图

```
┌─────────────────────────────────────────────────────────────────────────┐
│  ① 爬虫控制台菜单                                                          │
│  CattleGlobalPanel.vue → CattleGlobalCard.vue                            │
│  (src/views/system/crawler-console/)                                     │
└──────────────────────────┬──────────────────────────────────────────────┘
                           ↓ 点击"运行"/"一键采集全部"
┌─────────────────────────────────────────────────────────────────────────┐
│  ② 前端 API 层（采集控制）                                                 │
│  cattle-global-scripts.ts (兼容层) → cattle-global-ddd.ts                │
│  (src/api/system/)                                                      │
│  - startCGDDDFetch(source) / startCGDDDFetchAll()                       │
│  - createCGProgressWS() (WebSocket 进度)                                 │
└──────────────────────────┬──────────────────────────────────────────────┘
                           ↓ HTTP POST + WS
┌─────────────────────────────────────────────────────────────────────────┐
│  ③ 后端路由层                                                              │
│  router.py (739行, prefix=/api/v1/cattle-global)                        │
│  (backend/src/apps/crawler/cattle_global/api/)                          │
│  - POST /fetch/{source} → fire-and-forget, 返回 jobId                   │
│  - POST /fetch-all → 返回 job_id                                         │
│  - GET /sources → 数据源状态                                              │
│  - WS /ws/progress → 实时进度推送                                         │
│  挂载链: main.py → app_factory → router_registry → include_router       │
└──────────────────────────┬──────────────────────────────────────────────┘
                           ↓ 委托
┌─────────────────────────────────────────────────────────────────────────┐
│  ④ 应用层（CQRS）                                                         │
│  commands.py (24行) — FetchSourceCommand / FetchAllCommand              │
│  queries.py (52行) — 6 个查询对象                                          │
│  job_manager.py (269行) — JobManager 单例, 内存+SQLite 双持久化           │
│  handlers/ — FetchAllHandler / FetchSourceHandler / ...                 │
└──────────────────────────┬──────────────────────────────────────────────┘
                           ↓ 调用
┌─────────────────────────────────────────────────────────────────────────┐
│  ⑤ 采集器层                                                                │
│  base_collector.py (~430行) — BaseCollector(ABC)                        │
│  collectors/__init__.py (~165行) — COLLECTOR_REGISTRY (44 个采集器)       │
│  采集流程: _fetch_external() → adapter 写源 DB → _collect_table() 验证   │
└──────────────────────────┬──────────────────────────────────────────────┘
                           ↓ 委托
┌─────────────────────────────────────────────────────────────────────────┐
│  ⑥ 适配器层                                                                │
│  adapters/__init__.py (~90行) — 22 个 fetch_* 函数                     │
│  采集方式: REST API / ZIP 下载 / CSV 下载 / XLS 下载 / HTML 解析        │
└──────────────────────────┬──────────────────────────────────────────────┘
                           ↓ 写入
┌─────────────────────────────────────────────────────────────────────────┐
│  ⑦ 数据库写入层                                                            │
│  global_psd_db.py (291行) — Schema 定义 + 连接管理                        │
│  global_psd_repository.py (379行) — 手动 UPSERT (SELECT→INSERT/UPDATE)  │
│  usda_psd_puller.py (271行) — USDA FAS API 拉取                          │
│  _base_repositories.py (817行) — 4 个 SQLAlchemy 仓储                    │
│  crawl_log_repository.py (179行) — 采集日志                               │
│  incremental_utils.py (316行) — 增量采集工具                              │
│  写入 data/cattle_global/*.db (20+ 个 SQLite DB)                         │
└─────────────────────────────────────────────────────────────────────────┘
                           ↑ 数据查询（前端展示用）
┌─────────────────────────────────────────────────────────────────────────┐
│  ⑧ 后端查询 API 层                                                         │
│  balance_sheet.py — GET /balance-sheet/countries, /{code}               │
│  balance_sheet_admin.py — POST /pull, GET /status, /logs, /summary       │
│  trade_router.py — GET /trade/data (5 国)                                │
│  secex_router.py — GET /secex/* (5 个聚合端点)                           │
│  overseas_live_cattle_controller.py — GET /cepea/prices, /cme/prices      │
│  cattle_feature_bridge.py — 非路由, 供训练流水线                          │
└──────────────────────────┬──────────────────────────────────────────────┘
                           ↓ HTTP GET
┌─────────────────────────────────────────────────────────────────────────┐
│  ⑨ 前端展示层                                                              │
│  cattle-global.ts (948行) — 50+ 端点 API 函数                             │
│  global-balance.ts (198行) — 9 端点                                       │
│  overseas-live-cattle.ts (95行) — 4 端点                                  │
│  global-aggregator.ts (190行) — 6 步并行聚合                             │
│  Pinia Store (121行) — 5min TTL 缓存                                      │
│  GlobalDashboard.vue (116行) — 薄壳主面板                                 │
│  CattleGlobalHeader.vue (362行) — 导航+日期选择器                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 第一段：爬虫控制台菜单（前端入口）

### 2.1 CattleGlobalPanel.vue

- **路径**: `src/views/system/crawler-console/CattleGlobalPanel.vue`
- **行数**: ~430 行（含 template + script + style）
- **组件名**: `CattleGlobalPanel`

**职责**: 爬虫控制台中的 Cattle Global 面板，展示所有可用采集脚本并提供运行/停止/日志操作。

**UI 结构**:

- 头部：标题 + "一键采集全部"按钮 + 轮询状态指示器
- 4 个折叠分组：
  - 📡 核心数据更新（core）
  - 🌦️ 气候数据更新（climate）
  - 📦 批量导入（import）
  - 🚢 海运运价数据（shipping）

**脚本卡片**: 通过 `CATTLE_GLOBAL_CARDS` 常量定义 **62 个脚本卡片**，每个包含：

- `key`: 脚本标识（如 `usa`, `brazil`, `europe`）
- `displayName`: 显示名（如 "🇺🇸 美国"）
- `scriptName`: 脚本文件名
- `targetDb`: 目标数据库
- `group`: 分组（core/climate/import/shipping）
- `order`: 排序

**两种运行模式**:

- **DDD 模式**（`isCGDDDMode()` 为 true 时）: 调用 `fetchCGDDDSources()` / `startCGDDDFetch()` / `startCGDDDFetchAll()`
- **旧模式**: 调用 `getCattleGlobalAllStatus()` / `startCattleGlobalScript()`

**一键采集流程**（WebSocket 驱动）:

1. 建立 WebSocket 连接 `createCGProgressWS()`
2. 调用 `startCGDDDFetchAll()` → 后端立即返回 `{ jobId, totalSources }`
3. 通过 WS 接收 `onProgress` 和 `onAllCompleted` 回调
4. 30s 兜底超时：若 WS 断连，自动恢复按钮

**状态轮询**: `CRAWDER_POLL_INTERVAL_MS` 间隔轮询，WS 连接时跳过轮询

### 2.2 CattleGlobalCard.vue

- **路径**: `src/views/system/crawler-console/components/CattleGlobalCard.vue`
- **行数**: ~280 行（含 template + script）

**职责**: 单个采集脚本的状态卡片，展示运行状态、指标、日志。

**操作逻辑**:

- `handleStart()`:
  - `usda_psd` key → 走 `triggerUsdaPsdPull()`（独立路径）
  - DDD 模式 → `startCGDDDFetch(config.key)`
  - 旧模式 → `startCattleGlobalScript(config.key)`
- `handleStop()`: DDD → `stopCGDDDFetch()` / 旧 → `stopCattleGlobalScript()`
- `fetchLogs()`: `usda_psd` → `getUsdaPsdPullLogs()` / 其他 → `getCattleGlobalLogs()`

---

## 3. 第二段：前端 API 层（HTTP 调用）

### 3.1 cattle-global-scripts.ts（兼容层）

- **路径**: `src/api/system/cattle-global-scripts.ts`
- **行数**: ~200 行
- **状态**: `@deprecated` — 已委托 DDD API，保留兼容签名

**核心映射表**: `SCRIPT_KEY_TO_SOURCE` — 62 个老脚本 key → DDD sourceName 映射

**关键函数**: | 函数 | 职责 | |------|------| | `startCattleGlobalScript(scriptKey)` | 启动脚本：聚合类→`startCGDDDFetchAll()`，普通→`startCGDDDFetch(source)`，`usda_psd`→`triggerUsdaPsdPull()` | | `stopCattleGlobalScript(scriptKey)` | 停止脚本：映射后调 `stopCGDDDFetch()` | | `getCattleGlobalAllStatus()` | 获取全部状态：调 `fetchCGDDDSources()` + `getBalanceSheetStatus()`（usda_psd 单独） | | `getCattleGlobalLogs(scriptKey)` | 获取日志：映射后调 `fetchCGDDDJSON('/logs/{source}')` | | `clearCattleGlobalLogs(scriptKey)` | 清空日志：DELETE `/logs/{source}` |

### 3.2 cattle-global-ddd.ts（DDD API）

- **路径**: `src/api/system/cattle-global-ddd.ts`
- **行数**: ~150 行

**关键定义**: | 函数 | 后端端点 | |------|----------| | `fetchCGDDDSources()` | `GET /api/v1/cattle-global/sources` | | `fetchCGDDDSourceStatus(name)` | `GET /api/v1/cattle-global/sources/{name}` | | `startCGDDDFetch(name)` | `POST /api/v1/cattle-global/fetch/{name}` | | `startCGDDDFetchAll()` | `POST /api/v1/cattle-global/fetch-all` | | `getFetchAllStatus(jobId)` | `GET /api/v1/cattle-global/fetch-all/status/{jobId}` | | `stopCGDDDFetch(name)` | `POST /api/v1/cattle-global/stop/{name}` | | `createCGProgressWS()` | `WS /api/v1/cattle-global/ws/progress` |

**Feature Flag**: `VITE_CATTLE_GLOBAL_USE_DDD_MODE === 'true'` 控制 DDD/旧模式切换

---

## 4. 第三段：后端路由层（FastAPI 端点）

### 4.1 路由挂载链路

```
backend/main.py (47行)
  → core/app_factory.py: create_app()
    → core/router_registry.py: register_routers(app)
      → 自动发现 _DDD_ROUTER_MODULES 中的 "backend.src.apps.crawler.cattle_global.api.router"
        → app.include_router(router)  (router 自带 prefix=/api/v1/cattle-global)
```

**注意**: 任务指定路径 `backend/src/main.py` 不存在，实际入口为 `backend/main.py`。

### 4.2 router.py — 主路由

- **路径**: `backend/src/apps/crawler/cattle_global/api/router.py`
- **行数**: 739 行
- **路由 prefix**: `/api/v1/cattle-global`
- **认证依赖**: `get_current_user`

**15 个直接端点**:

| 方法 | 路径 | 函数 | 说明 |
| --- | --- | --- | --- |
| GET | `/sources` | `get_all_sources` | 所有数据源状态 |
| GET | `/sources/{name}` | `get_source_status` | 单个数据源状态 |
| POST | `/fetch/{name}` | `fetch_source` | 采集单个数据源（fire-and-forget） |
| POST | `/fetch-all` | `fetch_all` | 批量采集（fire-and-forget） |
| GET | `/fetch-all/status/{job_id}` | `get_fetch_all_status` | 查询 job 状态 |
| POST | `/stop/{name}` | `stop_source` | 停止采集 |
| GET | `/data/{source}/{table}` | `query_data` | 分页查询数据 |
| GET | `/schema/{source}/{table}` | `get_table_schema` | 表结构 |
| GET | `/tables` | `list_tables` | 列出所有表 |
| GET | `/stats` | `get_stats` | 统计概览 |
| GET | `/sources/health` | `get_all_sources_health` | 所有源健康状态 |
| GET | `/sources/{name}/health` | `get_source_health` | 单源健康详情 |
| GET | `/logs/{name}` | `get_crawl_logs` | 采集日志 |
| DELETE | `/logs/{name}` | `clear_crawl_logs` | 清空采集日志 |
| WS | `/ws/progress` | `ws_progress` | WebSocket 实时进度推送 |

**28+ 个子路由**通过 `router.include_router()` 挂载，涵盖：balance_sheet, balance_sheet_admin, china_beef, climate_extra, cold_storage, cost_benefit, ers_feed_grains, ers_livestock_outlook, mars_market, ams_lmr, nass_cattle_inventory, us_drought, oecd_meat, wasde, gee_ndvi, grace, secex, fao_router, agridata_extra, trade_router, shipping_router, shipping_excel_router, sample_data (4 国), usa_inventory_clean 等。

---

## 5. 第四段：应用层（Commands / Handlers / JobManager）

### 5.1 commands.py

- **路径**: `backend/src/apps/crawler/cattle_global/application/commands.py`
- **行数**: 24 行
- **3 个 frozen dataclass**: `FetchSourceCommand`, `FetchAllCommand`, `StopSourceCommand`

### 5.2 queries.py

- **路径**: `backend/src/apps/crawler/cattle_global/application/queries.py`
- **行数**: 52 行
- **6 个 frozen dataclass**: `GetSourceStatusQuery`, `GetAllStatusQuery`, `QueryDataQuery`, `GetTableSchemaQuery`, `ListTablesQuery`, `GetStatsQuery`

### 5.3 job_manager.py

- **路径**: `backend/src/apps/crawler/cattle_global/application/job_manager.py`
- **行数**: 269 行

**JobManager 单例**: 管理 fire-and-forget 异步任务

- **内存**: `dict[str, JobState]` + `asyncio.Lock` 线程安全
- **SQLite**: `data/cattle_global_jobs.db` → `jobs` 表
- **恢复**: 服务重启后从 SQLite 恢复 job 状态

**关键方法**: `create_job()`, `get_job()`, `update_source()`, `mark_completed()`, `is_any_running()`, `stop_all()`

### 5.4 handlers/

位于 `application/handlers/` 目录，包含：

- `FetchAllHandler` — 批量采集处理
- `FetchSourceHandler` — 单源采集处理
- `GetAllStatusHandler` / `GetSourceStatusHandler` — 状态查询
- `QueryDataHandler` — 数据查询
- `StopSourceHandler` — 停止采集
- `CrawlHealthHandler` — 健康检查
- `BalanceSheetHandler` / `BalanceSheetAdminHandler` — 供需平衡表
- 以及 `build_service()` 工厂函数

---

## 6. 第五段：采集器层（Collectors）

### 6.1 base_collector.py

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/base_collector.py`
- **行数**: ~430 行
- **核心**: `class BaseCollector(ABC)` — 44 个采集器的抽象基类

**采集流程**（两阶段）:

1. **`_fetch_external()`**（子类覆盖）: 委托 adapter 拉取外部数据并写入源 DB，超时 600s
2. **`_collect_table()`**: 逐表验证表存在 → 数据清洗 → 更新 checkpoint

**注意**: 基类不直接写 unified.db（已移除 upsert 逻辑）。

### 6.2 collectors/**init**.py — 注册表

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/collectors/__init__.py`
- **行数**: ~165 行
- **核心**: `COLLECTOR_REGISTRY` dict 映射 44 个采集器名称 → 类
- **`ALL_SOURCES`**: 从 REGISTRY 推导

### 6.3 代表性采集器

| 采集器 | source_name | 表数 | 写入 DB | 采集方式 |
| --- | --- | --- | --- | --- |
| `USACollector` | `usa` | 37 | `cattle_usa.db` | USDA NASS/ERS/AMS ZIP 下载 + 汇率同步 |
| `BrazilCollector` | `brazil` | 13 | `cattle_brazil.db` | SECEX REST API + CEPEA XLS + B3 期货 |
| `EuropeCollector` | `europe` | 8 | `cattle_europe.db` | Eurostat SDMX-JSON API（农业+贸易+存栏） |

---

## 7. 第六段：适配器层（Adapters）

### 7.1 adapters/**init**.py

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/adapters/__init__.py`
- **行数**: ~90 行
- **导出**: 22 个 `fetch_*` 函数 + `HttpClient` 类

### 7.2 采集方式分布

| 方式            | 适用国家/数据源                                                            |
| --------------- | -------------------------------------------------------------------------- |
| REST API        | SECEX(巴西)、Eurostat(欧洲)、Comtrade(UN)、MLA(澳大利亚)、NASA POWER(NDVI) |
| ZIP/CSV 下载    | USDA NASS/ERS/AMS(美国)、StatCan(加拿大)                                   |
| XLS 下载        | CEPEA(巴西)、World Bank Pink Sheet                                         |
| HTML 解析       | IPCVA(阿根廷)                                                              |
| Playwright 爬虫 | INAC(乌拉圭)                                                               |
| API + JSON      | OECD、IMF WEO、USDA FAS GATS/PSD、JMA(日本)、KREI(韩国)                    |

### 7.3 shared/config.py

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/shared/config.py`
- **行数**: ~130 行
- **核心**: `_load_env()`, `get_api_key()`, `get_statcan_proxy()`
- **API Key 映射**: 仅 `new_zealand → STATS_NZ_API_KEY`
- **VPN 代理**: 加拿大通过 `STATCAN_PROXY` 环境变量配置

---

## 8. 第七段：数据库写入层

### 8.1 global_psd_db.py — Schema 定义

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/db/global_psd_db.py`
- **行数**: 291 行
- **数据库路径**: `settings.DB_PATH_GLOBAL_PSD`（注释标注 `data/app/global_psd.db`）

**4 张表**:

| 表名 | 主键 | 关键列 | 用途 |
| --- | --- | --- | --- |
| `psd_countries` | `iso_code TEXT` | name_zh, name_en, region, is_eu, psd_code, data_source | 11 国元数据 |
| `psd_commodities` | `code TEXT` | name_zh, name_en, unit | 商品元数据 |
| `psd_raw` | `id INTEGER` | country_code, commodity_code, market_year, attribute_id, attribute_label, value, source, is_forecast, fetched_at; UNIQUE(country_code, commodity_code, market_year, attribute_label) | 原始 PS&D 数据 |
| `psd_pull_log` | `id INTEGER` | pull_at, trigger, status, countries_attempted, countries_succeeded, records_inserted, records_updated, error_message, duration_seconds | 拉取日志 |

**索引**: `idx_psd_raw_country`, `idx_psd_raw_year`, `idx_psd_raw_label`, `idx_pull_log_pull_at`

**写入方式**:

- `psd_countries`: **INSERT OR IGNORE** + **UPDATE**（幂等初始化）
- `psd_commodities`: **INSERT OR IGNORE**

### 8.2 global_psd_repository.py — 仓储层

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/db/global_psd_repository.py`
- **行数**: 379 行
- **核心 class**: `GlobalPsdRepository`（无状态，每次调用新建短生命周期连接）

**`upsert_raw()` 核心逻辑（最重要的写入方法）**:

1. 对每条记录，先 `SELECT id, value FROM psd_raw WHERE country_code=? AND commodity_code=? AND market_year=? AND attribute_label=?`
2. 不存在 → `INSERT INTO psd_raw (...)`
3. 存在且 value 不同 → `UPDATE psd_raw SET value=?, ... WHERE id=?`
4. 存在且 value 相同 → 跳过
5. 异常时 `conn.rollback()`

### 8.3 usda_psd_puller.py — API 拉取器

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/db/usda_psd_puller.py`
- **行数**: 271 行
- **核心 class**: `UsdaPsdPuller`

**写入流程**:

1. `full_refresh=True` → `self._repo.delete_all(commodity_code)` 清空
2. `self._repo.add_pull_log(status="running")` 创建日志
3. 串行遍历国家 × 商品：
   - `fetch_usda_psd_country(iso, commodity_code, None)` → DataFrame
   - `self._df_to_records(df)` → records
   - `self._repo.upsert_raw(records, commodity_code)` → (inserted, updated)
4. `UPDATE psd_pull_log SET status=?, ...` 回填日志状态

### 8.4 \_base_repositories.py — 基础仓储

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py`
- **行数**: 817 行
- **注意**: 任务指定文件名 `_base_repository.py`（单数）不存在，实际文件名为 `_base_repositories.py`（复数）

**4 个实现**:

| class | 数据库 | 写入方式 |
| --- | --- | --- |
| `SqlDataSourceRepository` | SQLAlchemy Session (cattle_global.db) | `save()` 仅 commit |
| `SqlFetchTaskRepository` | SQLAlchemy Session → `crawl_checkpoint` 表 | 手动 UPSERT (SELECT→INSERT/UPDATE) |
| `SqlCrawlCheckpointRepository` | SQLAlchemy Session → `crawl_checkpoint` 表 | 手动 UPSERT |
| `SqlDataQueryRepository` | sqlite3 直连源 DB (`settings.DB_PATHS`) | 只读查询 |

**`_SOURCE_META` 映射**: 43 个数据源 → DB 路径映射

**`crawl_checkpoint` 表结构**:

- `source_name`, `table_name`, `last_key`, `last_fetched`, `total_rows`, `extra_state`, `incremental_column`（默认 "date"）

### 8.5 crawl_log_repository.py

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/repositories/crawl_log_repository.py`
- **行数**: 179 行
- **核心 class**: `CrawlLogRepository`（SQLAlchemy Session）

**方法**: `save_log()` → INSERT, `get_recent_logs()` → SELECT, `delete_logs()` → DELETE, `get_health_stats()` → SELECT

**`crawl_log` 表**: source_name, table_name, status, rows_inserted, error_message, started_at, completed_at, created_at

### 8.6 incremental_utils.py

- **路径**: `backend/src/apps/crawler/cattle_global/infrastructure/shared/incremental_utils.py`
- **行数**: 316 行
- **职责**: 增量采集工具，基于 checkpoint 的增量拉取逻辑

---

## 9. 第八段：后端查询 API 层（前端读取数据的端点）

### 9.1 端点汇总（共 13 个 GET + 2 个 POST）

#### CEPEA/CME 活牛价格

| # | 方法 | 完整路径 | 数据源 DB | 用途 |
| --- | --- | --- | --- | --- |
| 1 | GET | `/api/v1/market-data/overseas/cepea/prices` | `overseas_live_cattle.db` → `cepea_brazil_prices` | CEPEA 巴西活牛价格 |
| 2 | GET | `/api/v1/market-data/overseas/cepea/cme/prices` | `overseas_live_cattle.db` → `cme_live_cattle_prices` | CME 活牛期货价格 |
| 3 | POST | `/api/v1/market-data/overseas/cepea/upload` | 同上 | 上传 CEPEA Excel |
| 4 | POST | `/api/v1/market-data/overseas/cepea/cme/upload` | 同上 | 上传 CME Excel |

#### 供需平衡表

| # | 方法 | 完整路径 | 数据源 DB | 用途 |
| --- | --- | --- | --- | --- |
| 5 | GET | `/api/v1/cattle-global/balance-sheet/countries` | `global_psd.db` → `psd_countries` | 10 国列表 |
| 6 | GET | `/api/v1/cattle-global/balance-sheet/{code}` | `global_psd.db` → `psd_raw` | 单国原始 PS&D 数据 |
| 7 | POST | `/api/v1/cattle-global/balance-sheet/admin/pull` | `global_psd.db` | 触发拉取 |
| 8 | GET | `/api/v1/cattle-global/balance-sheet/admin/status` | `global_psd.db` → `psd_pull_log` | 拉取状态 |
| 9 | GET | `/api/v1/cattle-global/balance-sheet/admin/logs` | `global_psd.db` → `psd_pull_log` | 拉取日志 |
| 10 | GET | `/api/v1/cattle-global/balance-sheet/admin/summary/{code}` | `global_psd.db` → `psd_raw` | 单国概览 |

#### 通用贸易（5 国）

| # | 方法 | 完整路径 | 数据源 DB | 用途 |
| --- | --- | --- | --- | --- |
| 11 | GET | `/api/v1/cattle-global/trade/data?table=...` | `cattle_japan.db` / `cattle_korea.db` / `cattle_mexico.db` / `cattle_paraguay.db` / `cattle_south_africa.db` | 5 国贸易数据 |

#### SECEX 巴西贸易

| # | 方法 | 完整路径 | 数据源 DB | 用途 |
| --- | --- | --- | --- | --- |
| 12 | GET | `/api/v1/cattle-global/secex/trade-summary` | `cattle_brazil.db` → `secex_trade` | 贸易汇总 |
| 13 | GET | `/api/v1/cattle-global/secex/trade-detail` | 同上 | 贸易明细 |
| 14 | GET | `/api/v1/cattle-global/secex/trade-by-transport` | 同上 | 运输方式聚合 |
| 15 | GET | `/api/v1/cattle-global/secex/trade-by-customs` | 同上 | 海关口岸聚合 |
| 16 | GET | `/api/v1/cattle-global/secex/trade-freight-trend` | 同上 | 运费保险费趋势 |

### 9.2 非路由数据桥接

- **`cattle_feature_bridge.py`** (~300 行): 从 6 个国别 DB 加载 10 个供给端特征，供 insight 训练流水线使用，**非前端查询端点**

### 9.3 海外活牛服务层

- **`overseas_live_cattle_service.py`** (~130 行): 纯服务层，被 controller 调用
  - 写入方式: `INSERT OR REPLACE`（基于 `date` 的 UNIQUE 约束）
  - 表: `cepea_brazil_prices` (date, price_brl, price_usd), `cme_live_cattle_prices` (date, price, volume)

---

## 10. 第九段：前端展示层

### 10.1 API 层

| 文件                                     | 行数 | 端点数 | 职责                |
| ---------------------------------------- | ---- | ------ | ------------------- |
| `src/api/market/cattle-global.ts`        | 948  | 50+    | 主 API 层，统一入口 |
| `src/api/market/global-balance.ts`       | 198  | 9      | 供需平衡表 API      |
| `src/api/market/overseas-live-cattle.ts` | 95   | 4      | CEPEA/CME 活牛价格  |

**统一模式**: `createRawApi(API_PREFIX.CATTLE_GLOBAL)` + `authFetch`（JWT + 401 重试）+ `unwrapApiResponse`（运行时校验）

### 10.2 类型定义

- **`src/types/cattle-global.ts`** (8 行): barrel 索引文件，re-export 8 个子模块 (~1,899 行)
  - `common.ts` (152行), `climate.ts` (249行), `country.ts` (865行), `brazil.ts` (115行), `global.ts` (217行), `wasde.ts` (27行), `ddd.ts` (170行), `japan-estat.ts` (104行)

### 10.3 聚合层

- **`src/utils/cattle-global/global-aggregator.ts`** (190 行): `aggregateGlobalData()` — 6 步并行拉取

| 步骤 | 拉取内容            | API 调用                                                          |
| ---- | ------------------- | ----------------------------------------------------------------- |
| 1    | 11 国牛肉供需平衡表 | `getCountryBalanceSheet(iso)` × 11 (Promise.all)                  |
| 2-3  | 中国板块            | `getChinaTableData()` + `getChinaKpi()` (Promise.allSettled)      |
| 4    | 全球气候指数        | `getPdsi()` + `getSpei()` + `getNdvi()` (Promise.allSettled)      |
| 5    | Comtrade 贸易流向   | `getTableData('comtrade', 'comtrade_trade_by_partner', 1, 50000)` |
| 6    | FAO 供需平衡        | `getFaoSupplyDemand()`                                            |

**容错策略**: 每个子 API 独立降级，单点失败不阻塞整体

### 10.4 状态管理

- **`src/store/modules/cattle-global.ts`** (121 行): Pinia Store
  - `displayDateStart` / `displayDateEnd` — 持久化到 localStorage
  - `dashboardData[tab]` — 5 分钟 TTL 缓存
  - `loadTabData(tab)` — 检查 TTL → 调用 loader 注册表 → 更新缓存
  - `_loaderRegistry` — 运行时注入避免循环依赖

### 10.5 目标国家

- **`src/utils/cattle-global/global-target-countries.ts`** (34 行): 11 国清单 + 国旗 emoji
  - US(美国), BR(巴西), AR(阿根廷), UY(乌拉圭), AU(澳大利亚), NZ(新西兰), EU(欧盟), IN(印度), MX(墨西哥), RU(俄罗斯), CH(中国)

### 10.6 展示组件

| 组件                     | 行数 | 职责                                      |
| ------------------------ | ---- | ----------------------------------------- |
| `GlobalDashboard.vue`    | 116  | 薄壳主面板，无 fetch 逻辑，prop 注入数据  |
| `CattleGlobalHeader.vue` | 362  | 头部导航 + 国家 Tab + 日期选择器 + 时间戳 |

**GlobalDashboard 子组件**:

- `BalanceSheetSection` × 10 国（通过 slot 循环注入）
- `ChinaBeefSection` — 中国 4 段公式表
- `OecdMeatConsumptionChart` — OECD-FAO 牛肉消费（独立加载）
- `MacroSection` — 宏观经济
- `ComtradeSection` — 贸易流向

### 10.7 前端数据流

```
用户交互 (CattleGlobalHeader)
  → Store (loadTabData + 5min TTL)
    → Aggregator (并行拉取 11国 + 中国×2 + 气候×3 + Comtrade + FAO)
      → API 层 (cattle-global.ts + global-balance.ts)
        → 后端 /api/v1/cattle-global/*
  → GlobalDashboard (薄壳, slot 注入各国 Section)
```

---

## 11. 数据库文件清单

### 11.1 采集器写入的国别 DB

位于 `data/cattle_global/` 目录：

| DB 文件                  | 国家/数据源         | 采集器               |
| ------------------------ | ------------------- | -------------------- |
| `cattle_argentina.db`    | 阿根廷              | ArgentinaCollector   |
| `cattle_australia.db`    | 澳大利亚            | AustraliaCollector   |
| `cattle_brazil.db`       | 巴西                | BrazilCollector      |
| `cattle_canada.db`       | 加拿大              | CanadaCollector      |
| `cattle_climate.db`      | 气候                | ClimateCollector     |
| `cattle_comtrade.db`     | UN Comtrade         | ComtradeCollector    |
| `cattle_europe.db`       | 欧洲                | EuropeCollector      |
| `cattle_fao.db`          | FAO                 | FaoCollector         |
| `cattle_global.db`       | 全球（OECD/IMF 等） | 多个                 |
| `cattle_japan.db`        | 日本                | JapanCollector       |
| `cattle_korea.db`        | 韩国                | KoreaCollector       |
| `cattle_mexico.db`       | 墨西哥              | MexicoCollector      |
| `cattle_mla.db`          | 澳大利亚 MLA        | MlaCollector         |
| `cattle_new_zealand.db`  | 新西兰              | NewZealandCollector  |
| `cattle_paraguay.db`     | 巴拉圭              | ParaguayCollector    |
| `cattle_south_africa.db` | 南非                | SouthAfricaCollector |
| `cattle_uk.db`           | 英国                | UkCollector          |
| `cattle_uruguay.db`      | 乌拉圭              | UruguayCollector     |
| `cattle_usa.db`          | 美国                | USACollector         |

### 11.2 特殊 DB

| DB 文件 | 用途 | 管理者 |
| --- | --- | --- |
| `data/app/global_psd.db` | USDA FAS PS&D 供需平衡表 | `global_psd_db.py` + `global_psd_repository.py` + `usda_psd_puller.py` |
| `data/app/overseas_live_cattle.db` | CEPEA/CME 活牛价格 | `overseas_live_cattle_service.py` |
| `data/cattle_global_jobs.db` | 采集任务状态 | `job_manager.py` |
| `backend/data/cattle_global_jobs.db` | 同上（后端根目录副本） | `job_manager.py` |

### 11.3 DB 写入方式汇总

| DB | 写入方式 | 说明 |
| --- | --- | --- |
| `global_psd.db` → `psd_raw` | 手动 UPSERT (SELECT→INSERT/UPDATE) | `GlobalPsdRepository.upsert_raw()` |
| `global_psd.db` → `psd_countries` | INSERT OR IGNORE + UPDATE | 幂等初始化 |
| `global_psd.db` → `psd_pull_log` | INSERT + UPDATE | 创建日志 + 回填状态 |
| `overseas_live_cattle.db` → 两表 | INSERT OR REPLACE | 基于 date UNIQUE 约束 |
| 国别 DB (各 cattle\_\*.db) | 由各 adapter 直接写入 | sqlite3 短生命周期连接 |
| `cattle_global.db` (SQLAlchemy) → `crawl_checkpoint` | 手动 UPSERT | SELECT→INSERT/UPDATE |
| `cattle_global.db` (SQLAlchemy) → `crawl_log` | INSERT | `session.add()` + `commit()` |

---

## 12. 问题与偏差

### 12.1 路径偏差

| 任务指定路径 | 实际路径 | 说明 |
| --- | --- | --- |
| `backend/src/main.py` | `backend/main.py` | 实际入口文件少 `src/` 层级 |
| `infrastructure/repositories/_base_repository.py` (单数) | `infrastructure/repositories/_base_repositories.py` (复数) | 实际文件名为复数 |

### 12.2 设计观察

1. **双模式架构**: DDD 模式 vs 旧模式通过 Feature Flag 切换，`cattle-global-scripts.ts` 作为兼容层
2. **Fire-and-forget**: 采集请求立即返回 jobId，后台 `asyncio.create_task` 执行，WS 推送进度
3. **短生命周期连接**: 所有 SQLite 连接均为按需创建、用完关闭，WAL 模式
4. **容错降级**: 前端聚合器中每个子 API 独立降级，单点失败不阻塞
5. **5 分钟 TTL 缓存**: Store 层数据缓存，仅日期范围持久化到 localStorage

---

**审计结论**: Cattle Global 板块端到端链路完整，从爬虫控制台菜单（62 个脚本卡片）→ 前端 API 层 → FastAPI 后端路由（15 个直接端点 + 28 个子路由）→ CQRS 应用层 → 44 个采集器 → 22 个适配器 → 20+ 个 SQLite 数据库 → 16 个前端查询端点 → 前端聚合展示。数据流清晰，各层职责分明。
