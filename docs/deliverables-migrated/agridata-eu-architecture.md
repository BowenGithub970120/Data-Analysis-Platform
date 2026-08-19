# Agridata API 集成 EU Tab — 系统架构设计

> 版本: v1.0 | 日期: 2026-07-20 | 作者: Bob (Architect) 关联 PRD: [agridata-eu-prd.md](./agridata-eu-prd.md)

---

## 一、实现方案 + 框架选型

### 1.1 核心挑战

| 挑战 | 说明 |
| --- | --- |
| **Agridata API 限流 (429)** | API 返回 `nextAccessTime` 字段，需等待后再重试 |
| **数据格式转换** | `dd/mm/yyyy` → `YYYY-MM-DD`；null price 需过滤 |
| **多品种采集** | 6 类端点（beef/pigmeat/sheep/dairy/rawMilk/taxud），P0 只启用 beef + cereals |
| **与现有 Eurostat 数据共存** | 共用 `cattle_europe.db`，不新建独立 DB |
| **前端三段映射** | cereals → S1 饲料段 / liveAnimals → S2 养殖段 / carcasses → S3 屠宰段 |

### 1.2 技术决策

| 决策点 | 选择 | 理由 |
| --- | --- | --- |
| **后端采集框架** | 继承 `BaseCollector` + 注册 `COLLECTOR_REGISTRY` | 复用现有 30+ 采集器框架，统一 checkpoint/日志/WebSocket |
| **HTTP 客户端** | 复用现有 `HttpClient`（aiohttp） | 已实现重试+限速+超时，429 退避需扩展 |
| **数据库** | SQLite `cattle_europe.db`（共用） | 与 Eurostat 数据共存，避免 DB 碎片化 |
| **前端图表** | `ChartTableCard` + `buildStackedLineChart`（已有） | 复用现有组件，S1 堆积图用已有 `buildStackedLineChart` |
| **数据提取器** | 新建 `extractAgridataPrices.ts` | 遵循现有 `extractors-core.ts` 模式 |
| **API 端点** | DDD 通用 `/data/{source}/{table}` 端点 | 无需新建专用端点，利用现有分页查询能力 |
| **定时调度** | 复用现有调度框架 | 与 Eurostat 采集共用调度体系 |

### 1.3 架构模式

```
┌─────────────────────────────────────────────────┐
│                  前端 (Vue 3)                      │
│  CountryUpstreamSection  CountryMidstreamSection  │
│       ↓ S2 (活牛)           ↓ S3 (胴体)           │
│  ForageSection              │                     │
│       ↓ S1 (谷物)           │                     │
│  ChartTableCard + buildStackedLineChart           │
│       ↓ extractAgridataPrices()                   │
│  /api/v1/cattle-global/data/agridata/*            │
└──────────────────────┬──────────────────────────┘
                       │ HTTP
┌──────────────────────┴──────────────────────────┐
│                后端 (FastAPI DDD)                  │
│  router.py → QueryDataHandler → sqlite3 直连      │
│  cattle_europe.db (SQLite)                        │
│    ├── euro_meat_prod (Eurostat, 已有)            │
│    ├── agridata_beef_prices (新建)                 │
│    ├── agridata_cereals_prices (新建)              │
│    ├── agridata_pigmeat_prices (P1)               │
│    └── ...                                        │
│                                                    │
│  AgridataCollector (继承 BaseCollector)            │
│    └── _fetch_external()                          │
│         ├── AgridataAdapter.fetch_beef_prices()   │
│         ├── AgridataAdapter.fetch_cereals_prices()│
│         └── ... (P1/P2 扩展)                      │
│              ↓ HTTP                                │
│     Agridata API (api.tech.ec.europa.eu/agrifood) │
└─────────────────────────────────────────────────┘
```

---

## 二、文件列表及相对路径

### 2.1 新建文件（后端）

| # | 文件路径 | 说明 |
| --- | --- | --- |
| 1 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py` | Agridata API 适配器（HTTP 调用 + 数据清洗） |
| 2 | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/agridata_collector.py` | Agridata 采集器（继承 BaseCollector） |

### 2.2 修改文件（后端）

| # | 文件路径 | 修改内容 |
| --- | --- | --- |
| 3 | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/__init__.py` | 注册 `AgridataCollector` 到 `COLLECTOR_REGISTRY` |
| 4 | `backend/core/config.py` | 新增 `"agridata": self.DB_PATH_EUROPE` 到 `DB_PATHS` |

### 2.3 新建文件（前端）

| # | 文件路径 | 说明 |
| --- | --- | --- |
| 5 | `src/utils/cattle-global/extractors-agridata.ts` | Agridata 数据提取器（extractAgridataBeefPrices / extractAgridataCerealsPrices） |

### 2.4 修改文件（前端）

| # | 文件路径 | 修改内容 |
| --- | --- | --- |
| 6 | `src/api/system/crawler-manage.ts` | 新增 `agridata` 到 `SCRIPT_KEY_TO_SOURCE`；`CATTLE_GLOBAL_CARDS` 新增 Agridata 卡片 |
| 7 | `src/views/market-analysis/cattle-global/components/sections/CountryUpstreamSection.vue` | EU Tab 的 `v-if` 条件：移除 `countryId !== 'europe'` 排除，改为读取 Agridata 活牛价格 |
| 8 | `src/views/market-analysis/cattle-global/components/sections/CountryMidstreamSection.vue` | EU Tab 时从 Agridata 读取胴体价格（在 useMidstreamCards 中添加） |
| 9 | `src/views/market-analysis/cattle-global/components/forage/ForageSection.vue` | EU Tab 时读取 Agridata 谷物价格堆积图 |
| 10 | `src/utils/cattle-global/country-aggregator.ts` | 聚合器中添加 Agridata 价格数据提取逻辑（EU 专属） |
| 11 | `src/utils/cattle-global/fetcher.ts` | 添加 Agridata 表到 `fetchCountryTables` 的 EU 数据源 |
| 12 | `src/types/cattle-global/country.ts` | `CountryAggregatedData.extended` 新增 `agridataBeefLivePrices` / `agridataBeefCarcassPrices` / `agridataCerealsPrices` 字段 |

---

## 三、数据结构和接口

### 3.1 数据库表设计（SQL DDL）

```sql
-- ============================================================
-- Agridata 牛肉价格表（P0 核心）
-- ============================================================
CREATE TABLE IF NOT EXISTS agridata_beef_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,      -- 成员国代码: "EU", "DE", "FR" ...
    member_state_name TEXT,               -- 成员国名称: "European Union", "Germany" ...
    product_category TEXT NOT NULL,       -- 产品类别: "liveAnimals", "carcasses"
    product_name TEXT NOT NULL,           -- 产品名称: "Adult male indicative price", "Young cattle" ...
    begin_date TEXT NOT NULL,             -- 价格起始日期 (YYYY-MM-DD)
    end_date TEXT,                        -- 价格结束日期 (YYYY-MM-DD)
    price REAL NOT NULL,                  -- 价格 (€/100Kg)
    price_currency TEXT DEFAULT 'EUR',
    price_unit TEXT DEFAULT '€/100Kg',
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(member_state_code, begin_date, product_category, product_name)
);

CREATE INDEX IF NOT EXISTS idx_agridata_beef_date
    ON agridata_beef_prices(member_state_code, begin_date);
CREATE INDEX IF NOT EXISTS idx_agridata_beef_category
    ON agridata_beef_prices(product_category, product_name);

-- ============================================================
-- Agridata 谷物价格表（P0 核心）
-- ============================================================
CREATE TABLE IF NOT EXISTS agridata_cereals_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,      -- 成员国代码
    member_state_name TEXT,               -- 成员国名称
    product_name TEXT NOT NULL,           -- 谷物名称: "Wheat", "Maize", "Barley" ...
    begin_date TEXT NOT NULL,             -- 价格起始日期
    end_date TEXT,
    price REAL NOT NULL,                  -- 价格 (€/tonne)
    price_currency TEXT DEFAULT 'EUR',
    price_unit TEXT DEFAULT '€/tonne',
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(member_state_code, begin_date, product_name)
);

CREATE INDEX IF NOT EXISTS idx_agridata_cereals_date
    ON agridata_cereals_prices(member_state_code, begin_date);

-- ============================================================
-- Agridata 猪肉价格表（P1）
-- ============================================================
CREATE TABLE IF NOT EXISTS agridata_pigmeat_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,
    member_state_name TEXT,
    product_category TEXT NOT NULL,
    product_name TEXT NOT NULL,
    begin_date TEXT NOT NULL,
    end_date TEXT,
    price REAL NOT NULL,
    price_currency TEXT DEFAULT 'EUR',
    price_unit TEXT DEFAULT '€/100Kg',
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(member_state_code, begin_date, product_category, product_name)
);

-- ============================================================
-- Agridata 羊肉价格表（P1）
-- ============================================================
CREATE TABLE IF NOT EXISTS agridata_sheep_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,
    member_state_name TEXT,
    product_category TEXT NOT NULL,
    product_name TEXT NOT NULL,
    begin_date TEXT NOT NULL,
    end_date TEXT,
    price REAL NOT NULL,
    price_currency TEXT DEFAULT 'EUR',
    price_unit TEXT DEFAULT '€/100Kg',
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(member_state_code, begin_date, product_category, product_name)
);
```

### 3.2 API 接口定义

#### 后端 FastAPI 端点

所有 Agridata 数据通过现有 DDD 通用端点查询，无需新建专用路由：

```
GET /api/v1/cattle-global/data/agridata/agridata_beef_prices
  ?page=1&page_size=500
  → { rows: [...], total: N, page: 1, pageSize: 500 }

GET /api/v1/cattle-global/data/agridata/agridata_cereals_prices
  ?page=1&page_size=500
  → { rows: [...], total: N, page: 1, pageSize: 500 }
```

#### 采集管理端点（已有，无需新建）

```
POST /api/v1/cattle-global/fetch/agridata
  → { success: true, taskId: "...", sourceName: "agridata", status: "running" }

GET  /api/v1/cattle-global/sources/agridata
  → { source: "agridata", country: "EU", status: "idle", tables: [...], totalRows: N }

WS   /api/v1/cattle-global/ws/progress
  → 实时推送采集进度（sourceName="agridata" 的消息）
```

### 3.3 类图

```mermaid
classDiagram
    direction TB

    %% ── 领域层 ──
    class DataSourceType {
        <<enumeration>>
        API
        CSV_DOWNLOAD
        XLSX_DOWNLOAD
    }

    class FetchResult {
        +str source_name
        +str table_name
        +int rows_inserted
        +int rows_skipped
        +int rows_errors
        +float duration_seconds
        +bool success
    }

    class CrawlCheckpoint {
        +str source_name
        +str table_name
        +str last_key
        +datetime last_fetched
        +int total_rows
        +str extra_state
        +str incremental_column
    }

    %% ── 基础设施层 ──
    class BaseCollector {
        <<abstract>>
        +str source_name
        +DataSourceType source_type
        +list _TABLES
        +collect(**kwargs) FetchResult*
        +_fetch_external(full_refresh) FetchResult*
        +_collect_table(table_name, full_refresh) FetchResult
        +get_checkpoint(table_name) CrawlCheckpoint
        +save_checkpoint(table_name, last_key, total_rows)
        -_source_db_path str
        -_incremental_column str
    }

    class AgridataCollector {
        +source_name = "agridata"
        +source_type = API
        +_TABLES = ["agridata_beef_prices", "agridata_cereals_prices", ...]
        +_fetch_external(full_refresh) FetchResult
    }

    class AgridataAdapter {
        -HttpClient _client
        -str _base_url
        +fetch_beef_prices(db_path, full_refresh) dict
        +fetch_cereals_prices(db_path, full_refresh) dict
        +fetch_pigmeat_prices(db_path, full_refresh) dict
        +fetch_sheep_prices(db_path, full_refresh) dict
        +fetch_dairy_prices(db_path, full_refresh) dict
        +fetch_raw_milk_prices(db_path, full_refresh) dict
        +fetch_taxud_data(db_path, full_refresh) dict
        -_fetch_endpoint(endpoint, db_path, table_name) dict
        -_parse_date(ddmmyyyy) str
        -_clean_price(raw_price) float | None
        -_upsert_rows(conn, table_name, rows) int
    }

    class HttpClient {
        +get_json(url, params) Any
        +close()
        -_check_status(response, url)
        -delay float
        -max_retries int
    }

    %% ── API 层 ──
    class QueryDataHandler {
        +handle(query) PaginatedData
    }

    class COLLECTOR_REGISTRY {
        <<dict>>
        "agridata": AgridataCollector
    }

    %% ── 前端 ──
    class CountryUpstreamSection {
        -hasPriceTrend computed
        -priceTrendOption computed
        +props: countryId, data, loading
    }

    class CountryMidstreamSection {
        +useMidstreamCards(countryId, data, loading)
    }

    class ForageSection {
        -foragePriceOption computed
        +props: data, countryId, open
    }

    class extractAgridataBeefPrices {
        +extractAgridataLivePrices(allTables) PriceSeries[]
        +extractAgridataCarcassPrices(allTables) PriceSeries[]
    }

    class extractAgridataCerealsPrices {
        +extractAgridataCereals(allTables) PriceSeries[]
    }

    class ChartTableCard {
        +props: title, option, meta, loading, height
    }

    class buildStackedLineChart {
        +buildStackedLineChart(series, title, meta) EChartsOption
    }

    %% ── 关系 ──
    BaseCollector <|-- AgridataCollector : 继承
    BaseCollector --> FetchResult : 返回
    BaseCollector --> CrawlCheckpoint : 管理
    AgridataCollector --> AgridataAdapter : 调用
    AgridataAdapter --> HttpClient : 使用
    COLLECTOR_REGISTRY --> AgridataCollector : 注册
    QueryDataHandler --> AgridataCollector : 查询源DB

    CountryUpstreamSection --> ChartTableCard : 渲染
    CountryUpstreamSection --> extractAgridataBeefPrices : 数据提取
    CountryMidstreamSection --> extractAgridataBeefPrices : 数据提取
    ForageSection --> extractAgridataCerealsPrices : 数据提取
    ForageSection --> buildStackedLineChart : 堆积图
    ForageSection --> ChartTableCard : 渲染
```

---

## 四、程序调用流程

### 4.1 采集→入库→API→前端展示 全链路时序图

```mermaid
sequenceDiagram
    actor 运维人员
    actor 研究员

    participant CattleGlobalPanel as CattleGlobalPanel<br/>(爬虫控制台)
    participant Router as router.py<br/>(FastAPI)
    participant Handler as FetchSourceHandler
    participant Collector as AgridataCollector
    participant Adapter as AgridataAdapter
    participant AgridataAPI as Agridata API<br/>(api.tech.ec.europa.eu)
    participant SQLite as cattle_europe.db<br/>(SQLite)

    participant CountryUpstream as CountryUpstreamSection<br/>(S2 养殖段)
    participant ForageSection as ForageSection<br/>(S1 饲料段)
    participant CountryMidstream as CountryMidstreamSection<br/>(S3 屠宰段)
    participant Extractor as extractors-agridata.ts
    participant Aggregator as country-aggregator.ts
    participant Fetcher as fetcher.ts

    Note over 运维人员,SQLite: ═══ 采集阶段 ═══

    运维人员->>CattleGlobalPanel: 点击 "开始采集" (Agridata 卡片)
    CattleGlobalPanel->>Router: POST /fetch/agridata
    Router->>Handler: FetchSourceCommand(source="agridata")
    Handler->>Collector: collect(full_refresh=False)

    Collector->>Collector: get_checkpoint("agridata_beef_prices")
    Collector->>Adapter: fetch_beef_prices(db_path, full_refresh=False)

    Note over Adapter: 遍历 liveAnimals + carcasses 类别

    loop 分页拉取
        Adapter->>AgridataAPI: GET /api/beef/prices?page=N
        AgridataAPI-->>Adapter: JSON { data: [...], nextPage }

        alt 429 Rate Limited
            Adapter->>Adapter: 等待 nextAccessTime 秒
            Adapter->>AgridataAPI: 重试
        end

        Adapter->>Adapter: 日期转换 dd/mm/yyyy → YYYY-MM-DD
        Adapter->>Adapter: 过滤 null price
        Adapter->>SQLite: INSERT OR REPLACE agridata_beef_prices
    end

    Adapter-->>Collector: {inserted: N, skipped: M, errors: 0}

    Collector->>Adapter: fetch_cereals_prices(db_path, full_refresh=False)

    loop 分页拉取
        Adapter->>AgridataAPI: GET /api/cereals/prices?page=N
        AgridataAPI-->>Adapter: JSON { data: [...], nextPage }
        Adapter->>SQLite: INSERT OR REPLACE agridata_cereals_prices
    end

    Adapter-->>Collector: {inserted: N, skipped: M, errors: 0}

    Collector->>Collector: save_checkpoint("agridata_beef_prices", last_key)
    Collector->>Collector: save_checkpoint("agridata_cereals_prices", last_key)
    Collector-->>Handler: FetchResult(success=True)
    Handler-->>Router: FetchSourceResponse
    Router-->>CattleGlobalPanel: { success: true, rowsFetched: N }

    Note over 研究员,Extractor: ═══ 前端查询阶段 ═══

    研究员->>CountryUpstream: 打开 EU Tab → S2 养殖段
    CountryUpstream->>Aggregator: aggregateCountryData("europe", ...)
    Aggregator->>Fetcher: fetchCountryTables("europe")
    Fetcher->>Router: GET /data/agridata/agridata_beef_prices?page_size=2000
    Router->>SQLite: SELECT * FROM agridata_beef_prices
    SQLite-->>Router: rows[]
    Router-->>Fetcher: { rows, total }
    Fetcher-->>Aggregator: allTables

    Aggregator->>Extractor: extractAgridataLivePrices(allTables)
    Extractor->>Extractor: 过滤 product_category="liveAnimals"
    Extractor->>Extractor: 按 member_state_code 分组 → PriceSeries[]
    Extractor-->>Aggregator: PriceSeries[] (活牛价格)

    Aggregator-->>CountryUpstream: CountryAggregatedData (含 priceTrend)

    CountryUpstream->>CountryUpstream: buildStackedLineChart(series, "欧盟活牛周度价格")
    CountryUpstream->>研究员: 渲染堆积折线图 (27 成员国)

    研究员->>ForageSection: 查看 S1 饲料段
    ForageSection->>Extractor: extractAgridataCereals(allTables)
    Extractor-->>ForageSection: PriceSeries[] (谷物价格)
    ForageSection->>ForageSection: buildStackedLineChart(series, "欧盟谷物价格")
    ForageSection->>研究员: 渲染堆积折线图

    研究员->>CountryMidstream: 查看 S3 屠宰段
    CountryMidstream->>Extractor: extractAgridataCarcassPrices(allTables)
    Extractor-->>CountryMidstream: PriceSeries[] (胴体价格)
    CountryMidstream->>研究员: 渲染堆积折线图
```

---

## 五、任务列表

### 任务总览

| 任务 | 名称                         | 文件数 | 优先级 | 依赖 |
| ---- | ---------------------------- | ------ | ------ | ---- |
| T01  | 项目基础设施：后端采集链路   | 4      | P0     | -    |
| T02  | 前端数据提取器 + 类型定义    | 3      | P0     | T01  |
| T03  | 前端 EU Tab 三段图表集成     | 4      | P0     | T02  |
| T04  | 前端爬虫控制台 Agridata 卡片 | 1      | P0     | T01  |
| T05  | 定时调度 + P1/P2 扩展        | 2      | P1     | T01  |

### T01：项目基础设施 — 后端采集链路

**目标**：Agridata API 适配器 + 采集器 + 注册 + DB 配置

**源文件**：

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py`（新建）
- `backend/src/apps/crawler/cattle_global/infrastructure/collectors/agridata_collector.py`（新建）
- `backend/src/apps/crawler/cattle_global/infrastructure/collectors/__init__.py`（修改）
- `backend/core/config.py`（修改）

**依赖**：无

**优先级**：P0

**说明**：

- Adapter 实现 6 类端点的 HTTP 调用（P0 启用 beef + cereals，其余端点代码预埋但暂不调用）
- 处理 429 限流退避（等待 `nextAccessTime`）
- 日期格式转换 + null price 过滤 + `member_state_code` 标准化
- Collector 继承 `BaseCollector`，`source_name="agridata"`，`_TABLES` 按阶段配置
- `_fetch_external()` 中按顺序调用 Adapter 方法
- 注册到 `COLLECTOR_REGISTRY` 和 `DB_PATHS`

**复杂度**：高（全新 Adapter 需处理分页/限流/清洗/去重）

### T02：前端数据提取器 + 类型定义

**目标**：Agridata 数据提取函数 + TypeScript 类型扩展

**源文件**：

- `src/utils/cattle-global/extractors-agridata.ts`（新建）
- `src/types/cattle-global/country.ts`（修改）
- `src/utils/cattle-global/fetcher.ts`（修改）

**依赖**：T01（需要后端能返回 Agridata 表数据）

**优先级**：P0

**说明**：

- `extractAgridataLivePrices(allTables)` → `PriceSeries[]`（过滤 `product_category="liveAnimals"`，按 `member_state_code` 分组）
- `extractAgridataCarcassPrices(allTables)` → `PriceSeries[]`（过滤 `product_category="carcasses"`，默认显示 "Adult male indicative price"）
- `extractAgridataCerealsPrices(allTables)` → `PriceSeries[]`（按 `product_name` 分组）
- 在 `CountryAggregatedData.extended` 中添加 `agridataBeefLivePrices`、`agridataBeefCarcassPrices`、`agridataCerealsPrices`
- 在 `fetcher.ts` 中为 EU 添加 `agridata_beef_prices` / `agridata_cereals_prices` 到查询表列表

**复杂度**：中（遵循现有 extractor 模式，类型扩展清晰）

### T03：前端 EU Tab 三段图表集成

**目标**：S1 饲料段（谷物堆积图）、S2 养殖段（活牛堆积图）、S3 屠宰段（胴体堆积图）

**源文件**：

- `src/views/market-analysis/cattle-global/components/sections/CountryUpstreamSection.vue`（修改）
- `src/views/market-analysis/cattle-global/components/sections/CountryMidstreamSection.vue`（修改，或 `use-midstream-cards.ts`）
- `src/views/market-analysis/cattle-global/components/forage/ForageSection.vue`（修改）
- `src/utils/cattle-global/country-aggregator.ts`（修改）

**依赖**：T02（需要提取器函数）

**优先级**：P0

**说明**：

- **CountryUpstreamSection**：移除 `countryId !== 'europe'` 的价格图表排除条件；EU 时用 `buildStackedLineChart` 渲染活牛价格（27 成员国堆积）
- **CountryMidstreamSection**（`use-midstream-cards.ts`）：EU 时添加 Agridata 胴体价格图表（默认显示 "Adult male indicative price"）
- **ForageSection**：EU 时添加 Agridata 谷物价格堆积图（小麦/玉米/大麦等按品种分组）
- **country-aggregator.ts**：EU 聚合时调用 Agridata 提取器，将数据注入对应字段

**复杂度**：高（涉及 3 个 Section 组件的条件逻辑修改 + 聚合器数据流调整）

### T04：前端爬虫控制台 Agridata 卡片

**目标**：CattleGlobalPanel 新增 Agridata 采集卡片

**源文件**：

- `src/api/system/crawler-manage.ts`（修改）

**依赖**：T01（后端 Collector 已注册，`POST /fetch/agridata` 可用）

**优先级**：P0

**说明**：

- `SCRIPT_KEY_TO_SOURCE` 新增 `agridata: 'agridata'`
- `CattleGlobalScriptKey` 类型新增 `'agridata'`
- `CATTLE_GLOBAL_CARDS` 新增条目：`{ key: 'agridata', displayName: '🇪🇺 Agridata 价格', group: 'core', order: 3.5, badges: ['牛肉', '谷物'], ... }`

**复杂度**：低（纯配置添加，遵循现有卡片模式）

### T05：定时调度 + P1/P2 扩展

**目标**：定时调度配置 + pigmeat/sheep 端点接入 + 前端预留

**源文件**：

- `backend/src/apps/crawler/cattle_global/infrastructure/collectors/agridata_collector.py`（修改）
- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py`（修改）

**依赖**：T01（Adapter 和 Collector 已存在，只需扩展）

**优先级**：P1

**说明**：

- Collector `_TABLES` 扩展：`agridata_pigmeat_prices` / `agridata_sheep_prices`
- `_fetch_external()` 中添加 pigmeat + sheep 调用（P1）
- 定时调度：在 Collector 中配置 cron（每周一凌晨 2:00），复用现有调度框架
- 前端 S3 屠宰段预留猪肉价格入口（默认折叠）
- P2 的 milk/dairy/taxud 端点代码预埋在 Adapter 中，暂不启用

**复杂度**：低（扩展现有 Adapter/Collector，增加表名和端点调用）

---

## 六、依赖包列表

### 6.1 Python（无新增）

Agridata 适配器复用现有依赖：

```
- aiohttp (已安装) — HTTP 异步请求
- sqlite3 (内置)    — 数据写入
```

无需新增 Python 依赖。

### 6.2 npm（无新增）

前端复用现有 ECharts + 组件库：

```
- echarts (已安装)     — 图表渲染
- vue (已安装)          — 框架
- pinia (已安装)        — 状态管理
```

无需新增 npm 依赖。

---

## 七、共享知识

### 7.1 命名规范

| 域              | 规范                      | 示例                                  |
| --------------- | ------------------------- | ------------------------------------- |
| **Python 文件** | snake_case                | `agridata_adapter.py`                 |
| **Python 类**   | PascalCase                | `AgridataCollector`                   |
| **DB 表名**     | `{source}_{data_type}`    | `agridata_beef_prices`                |
| **DB 列名**     | snake_case                | `member_state_code`                   |
| **TS 文件**     | kebab-case                | `extractors-agridata.ts`              |
| **TS 函数**     | camelCase, `extract` 前缀 | `extractAgridataLivePrices()`         |
| **TS 类型**     | PascalCase, 复用已有      | `PriceSeries`, `PricePoint`           |
| **API 路径**    | kebab-case                | `/data/agridata/agridata_beef_prices` |
| **source_name** | lowercase, snake_case     | `"agridata"`                          |

### 7.2 数据格式约定

| 项 | 规范 |
| --- | --- |
| **日期格式** | 统一 `YYYY-MM-DD`（API 返回 `dd/mm/yyyy` 需转换） |
| **价格空值** | API 返回 `null` 的价格记录直接过滤，不写入 DB |
| **成员国代码** | 使用 API 原始代码（如 `"EU"`, `"DE"`, `"FR"`），`"European Union"` → 前端显示 `"EU"` |
| **去重键** | `(member_state_code, begin_date, product_category, product_name)` — UNIQUE 约束 |
| **价格单位** | beef/pigmeat/sheep: `€/100Kg`；cereals: `€/tonne` |
| **Checkpoint key** | `begin_date` 作为增量列（`_incremental_column = "begin_date"`） |
| **全量采集** | `full_refresh=True` 时忽略 checkpoint，清空目标表后重新写入 |
| **增量采集** | `full_refresh=False` 时只拉 `begin_date > last_key` 的数据（最近 30 天） |

### 7.3 错误处理模式

| 场景                 | 处理方式                                                   |
| -------------------- | ---------------------------------------------------------- |
| **API 429 限流**     | 等待 `nextAccessTime` 指定的秒数后重试，最多 5 次          |
| **API 5xx**          | `HttpClient` 自动退避重试（已有），最多 5 次               |
| **API 数据结构变化** | 解析时做 schema 校验，异常时写 error 日志，跳过该批次      |
| **DB 写入失败**      | 捕获异常，返回 `FetchResult(success=False, rows_errors=N)` |
| **网络超时**         | `HttpClient` 默认 30s 超时，自动重试                       |
| **采集器未注册**     | `COLLECTOR_REGISTRY.get("agridata")` 为 None 时返回 404    |
| **前端数据为空**     | 显示 EmptyState "暂无价格数据"（variant="no-data"）        |

### 7.4 采集器生命周期

```
创建 Collector(db_session) → collect(**kwargs)
  → _fetch_external(full_refresh)    ← 子类实现：调 Adapter 拉数据写 DB
  → _collect_table(table_name, ...)  ← 基类实现：验证表存在 + 清洗 + 更新 checkpoint
  → 返回 FetchResult
```

### 7.5 前端数据流

```
fetcher.ts (fetchCountryTables)
  → country-aggregator.ts (aggregateCountryData)
    → extractors-agridata.ts (extractAgridataLivePrices / ...)
  → CountryAggregatedData
    → CountryUpstreamSection / CountryMidstreamSection / ForageSection
      → buildStackedLineChart → ChartTableCard
```

---

## 八、待明确事项

### 8.1 ⚠️ 谷物端点待验证

PRD 中提到了 `/api/cereals/prices` 端点用于获取谷物价格数据。当前 Agridata API 文档中未明确列出此端点。**在 T01 实现前需要先验证**：

- 端点是否存在于 `api.tech.ec.europa.eu/agrifood/api/cereals/prices`
- 如果不存在，备选方案：使用 FAO 谷物价格数据（已有 `fao_prices` 表）替代
- 或者从 Agridata 其他端点（如 `/api/crop/prices`）获取

**影响范围**：Adapter 的 `fetch_cereals_prices()` 方法、DB 表 `agridata_cereals_prices`、前端 ForageSection 的谷物堆积图。

### 8.2 堆积图组件确认

项目中已有 `buildStackedLineChart()`（位于 `src/utils/cattle-global/echarts/line.ts:272`），无需新建 `StackedAreaChart` 组件。但需确认：

- 该函数是否支持 27 条线（27 成员国）的图例展示（`legend.type='scroll'` 已支持）
- 是否需要为 EU 场景定制颜色方案

### 8.3 API 认证方式

当前假设 Agridata API 为公开 API，无需 API Key。如果实际需要认证：

- Adapter 需添加 API Key 请求头
- 需在 settings 中配置 `AGRIDATA_API_KEY`

### 8.4 全量采集数据量估算

- 27 成员国 × ~800 周（2010 至今）× 6-8 产品类别 ≈ 130K-170K 行（beef）
- 27 成员国 × ~800 周 × 5-8 谷物品种 ≈ 100K-130K 行（cereals）
- 首次全量采集预计耗时 5-15 分钟（取决于 API 限流频率）

### 8.5 前端成员国筛选器

PRD 提到"前端下拉切换成员国"。当前设计为堆积图显示全部 27 国，不做筛选器（用户可在图例中切换显示/隐藏特定国家）。如果后续需要下拉筛选器，可在 T03 中额外添加。

### 8.6 谷物数据的时间粒度

Agridata 谷物价格可能是周度数据（与 beef 端点一致），但也可能是月度数据。如果是月度数据，ForageSection 的图表频率需要调整。当前假设为周度。

---

## 附录 A：任务依赖图

```mermaid
graph TD
    T01["T01: 后端采集链路<br/>(adapter + collector + 注册 + 配置)"]
    T02["T02: 前端提取器 + 类型定义<br/>(extractors-agridata + types + fetcher)"]
    T03["T03: 前端 EU Tab 三段图表<br/>(S1饲料 + S2养殖 + S3屠宰)"]
    T04["T04: 爬虫控制台卡片<br/>(CATTLE_GLOBAL_CARDS + SCRIPT_KEY)"]
    T05["T05: 定时调度 + P1/P2 扩展<br/>(pigmeat/sheep + cron)"]

    T01 --> T02
    T01 --> T04
    T02 --> T03
    T01 --> T05

    style T01 fill:#4CAF50,color:#fff
    style T02 fill:#2196F3,color:#fff
    style T03 fill:#FF9800,color:#fff
    style T04 fill:#9C27B0,color:#fff
    style T05 fill:#607D8B,color:#fff
```

## 附录 B：关键实现检查清单

- [ ] T01: Adapter 能否正确解析 Agridata JSON 响应（字段映射确认）
- [ ] T01: 429 限流退避逻辑是否正常工作
- [ ] T01: `INSERT OR REPLACE` 去重是否按预期工作
- [ ] T02: `extractAgridataLivePrices` 分组逻辑（按 member_state_code）是否正确
- [ ] T03: EU Tab 不再显示 EmptyState "暂无数据"，而是显示 Agridata 图表
- [ ] T03: 堆积图 27 国图例滚动是否正常
- [ ] T04: Agridata 卡片采集后日志/状态是否正常显示
- [ ] T05: 定时调度是否在周一凌晨 2:00 正确触发
