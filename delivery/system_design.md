# 巴西 Dashboard 上游-国际板块 — 系统设计文档

> 基于 PRD v1.0 + DB 查询结果，Bob（架构师）设计  
> 日期：2025-07-08

---

## Part A: 系统设计

### 1. 实现方案

#### 1.1 核心技术挑战

| 挑战 | 分析 |
|------|------|
| **OWID 数据源退役** | `DEPRECATED_SOURCES` 已标记 `owid`，`CROSS_SOURCE_FILTERS` 中 7 国各 2 条 owid 配置需删除（14条），`COUNTRY_META_MAP` 中 `inventory`/`production` 的 source 需从 OWID 改为 FAO |
| **FAO 价格数据提取** | 从跨国源 `cattle_fao__fao_prices` 中按 `element` 字段区分 USD 价格和 PPI 指数，按 `item` 字段筛选牛肉相关商品 |
| **COMTRADE 贸易数据提取** | 从跨国源 `cattle_comtrade__comtrade_trade` 中按 `flow` 字段（X=出口, M=进口）和 HS 编码数组过滤 |
| **复用现有 Builder** | `buildMultiLineChart`、`buildStackedLineChart`、`buildAreaChart` 已存在，无需新建 |
| **BrazilAggregatedData 类型扩展** | 新增 5 个字段，兼容现有中下游图表不变 |

#### 1.2 框架和库选型

| 类别 | 选型 | 理由 |
|------|------|------|
| 前端框架 | Vue 3 + Composition API | 项目现有技术栈，不改变 |
| 类型系统 | TypeScript | 项目现有 |
| 图表库 | ECharts 5（通过 echarts-builder 封装） | 项目现有，`buildMultiLineChart`/`buildStackedLineChart`/`buildAreaChart` 已可用 |
| UI 组件 | Element Plus + ChartTableCard | 项目现有 |
| 数据聚合 | 纯函数（country-aggregator.ts） | 项目现有模式 |
| 数据库 | SQLite（cattle_fao.db / cattle_comtrade.db） | 项目现有，通过后端 API 访问 |
| 外部依赖 | **无新增** | 本次改动不引入任何新包 |

#### 1.3 架构模式

沿用现有 MVC 分层：
- **Model（类型层）**: `src/types/cattle-global.ts` — `BrazilAggregatedData` 接口扩展
- **Service（数据层）**: `src/utils/cattle-global/country-aggregator.ts` — 新增 5 个 `extract*` 函数 + 修改 `aggregateBrazilData()`
- **View（展示层）**: `src/views/market-analysis/cattle-global/components/BrazilDashboard.vue` — 新增 "上游-国际" ChainSection + 5 张 ChartTableCard

```
┌─────────────────────────────────────────────────────┐
│  BrazilDashboard.vue (View)                         │
│  ┌───────────────────────────────────────────────┐  │
│  │  ChainSection "上游-国际" (NEW)                │  │
│  │  ├─ ChartTableCard A1: FAO 生产者价格(USD)    │  │
│  │  ├─ ChartTableCard A2: FAO 生产者价格指数(PPI)│  │
│  │  ├─ ChartTableCard A3: COMTRADE 出口金额      │  │
│  │  ├─ ChartTableCard A4: COMTRADE 进口金额      │  │
│  │  └─ ChartTableCard A5: 贸易差额(净出口)       │  │
│  └───────────────────────────────────────────────┘  │
│                      ↓ 读取                         │
│  BrazilAggregatedData (Model - extended)            │
│                      ↑ 构建                         │
│  aggregateBrazilData() → 5 new extract*() (Service) │
│                      ↑ 数据源                        │
│  cattle_fao.db / cattle_comtrade.db                 │
└─────────────────────────────────────────────────────┘
```

---

### 2. 文件列表

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `src/types/cattle-global.ts` | **修改** | `BrazilAggregatedData` 新增 5 个字段 |
| `src/utils/cattle-global/country-aggregator.ts` | **修改** | (1) 删除 `CROSS_SOURCE_FILTERS` 中 7 国 owid 配置 (2) 修改 `COUNTRY_META_MAP` 中 OWID→FAO (3) `aggregateBrazilData()` 新增跨源加载 + 5 个 extract 函数 |
| `src/views/market-analysis/cattle-global/components/BrazilDashboard.vue` | **修改** | 新增"上游-国际"ChainSection + 5 张 ChartTableCard + computed 选项 |
| `src/api/market/cattle-global.ts` | **修改** | `DEPRECATED_SOURCES` 确认已含 `owid`（无需改动，仅确认） |

---

### 3. 数据结构与接口

#### 3.1 DB 查询结果（关键数据）

**FAO `fao_prices` 表 — 巴西牛肉相关商品：**

| item (精确值) | USD | PPI |
|---------------|-----|-----|
| `Meat of cattle with the bone, fresh or chilled` | ✅ | ✅ |
| `Meat of cattle with the bone, fresh or chilled (biological)` | ✅ | ✅ |
| `Raw milk of cattle` | ✅ | ✅ |
| `Livestock` | ❌ | ✅ |
| `Meat, Total` | ❌ | ✅ |

**结论**：USD 价格图可用 3 条线，PPI 指数图可用 5 条线。PRD 所述"4 商品"为近似值，以 DB 实际数据为准。

**COMTRADE `comtrade_trade` 表 — 巴西 (reporter_code=76)：**

| HS Code | 商品 |
|---------|------|
| 0102 | 活牛 |
| 0201 | 鲜冷牛肉 |
| 0202 | 冻牛肉 |
| 0206 | 牛杂碎 |
| 160250 | 牛肉制品 |

Flow: `X` = 出口, `M` = 进口。字段: `year`, `value_usd`, `qty_kg`, `hs_code`, `hs_name`, `flow`

#### 3.2 BrazilAggregatedData 类型扩展

```typescript
// 在 src/types/cattle-global.ts 的 BrazilAggregatedData 接口中新增以下 5 个字段：

export interface BrazilAggregatedData {
  // ... 现有字段保持不变 ...

  // ── v2.5 上游-国际板块（5 张图）──

  /** A1: FAO 牛肉产业生产者价格 (USD/tonne) — 多系列折线 */
  faoProducerPriceUsd: PriceSeries[]

  /** A2: FAO 牛肉产业生产者价格指数 (PPI, 2014-2016=100) — 多系列折线 */
  faoProducerPriceIndex: PriceSeries[]

  /** A3: 巴西牛肉相关品类出口金额 — 堆叠折线（按 HS 编码分组） */
  comtradeBeefExportStacked: PriceSeries[]

  /** A4: 巴西牛肉相关品类进口金额 — 堆叠折线（按 HS 编码分组） */
  comtradeBeefImportStacked: PriceSeries[]

  /** A5: 巴西牛肉贸易差额(净出口) — 单系列面积图 */
  comtradeBeefNetExport: PricePoint[]
}
```

#### 3.3 新增提取函数签名

```typescript
// 在 country-aggregator.ts 中新增：

/** 牛肉相关 HS 编码常量 */
const BEEF_HS_CODES = ['0102', '0201', '0202', '0206', '160250']

/** FAO 牛肉产业相关商品名（精确匹配 DB 中的 item 字段） */
const FAO_BEEF_ITEMS_USD = [
  'Meat of cattle with the bone, fresh or chilled',
  'Meat of cattle with the bone, fresh or chilled (biological)',
  'Raw milk of cattle',
]

const FAO_BEEF_ITEMS_PPI = [
  'Meat of cattle with the bone, fresh or chilled',
  'Meat of cattle with the bone, fresh or chilled (biological)',
  'Raw milk of cattle',
  'Livestock',
  'Meat, Total',
]

/** A1: 提取 FAO 生产者价格 USD/tonne（多系列折线） */
function extractFaoProducerPriceUsd(tables: Record<string, any[]>): PriceSeries[]

/** A2: 提取 FAO 生产者价格指数 PPI（多系列折线） */
function extractFaoProducerPriceIndex(tables: Record<string, any[]>): PriceSeries[]

/** A3: 提取 COMTRADE 牛肉出口金额（按 HS 编码分组堆叠） */
function extractComtradeBeefExport(tables: Record<string, any[]>): PriceSeries[]

/** A4: 提取 COMTRADE 牛肉进口金额（按 HS 编码分组堆叠） */
function extractComtradeBeefImport(tables: Record<string, any[]>): PriceSeries[]

/** A5: 提取 COMTRADE 牛肉贸易差额（净出口 = 出口 - 进口，单系列） */
function extractComtradeBeefNetExport(tables: Record<string, any[]>): PricePoint[]
```

#### 3.4 类图 (Mermaid)

```mermaid
classDiagram
    class BrazilAggregatedData {
        +PriceSeries[] stateSlaughterQuantity
        +PriceSeries[] stateSlaughterWeight
        +PriceSeries[] stateSlaughterUnits
        +PriceSeries[] categoryQuantity
        +PriceSeries[] categoryWeight
        +PriceSeries[] categoryAvgWeight
        +Object cepeaIpeaDual
        +PriceSeries[] cepeaMultiPriceBrl
        +PriceSeries[] cepeaMultiPriceUsd
        +PricePoint[] cepeaBezerroPeso
        +PriceSeries[] beefCattleRatio
        +OHLCPoint[] b3Futures
        +B3ContractGroup[] b3ContractGroups
        +String[] warnings
        +PriceSeries[] faoProducerPriceUsd
        +PriceSeries[] faoProducerPriceIndex
        +PriceSeries[] comtradeBeefExportStacked
        +PriceSeries[] comtradeBeefImportStacked
        +PricePoint[] comtradeBeefNetExport
    }

    class PriceSeries {
        +String name
        +PricePoint[] data
        +String unit
        +String frequency
        +String source
    }

    class PricePoint {
        +String date
        +Number value
    }

    class ChartMeta {
        +String frequency
        +String source
        +String unit
    }

    BrazilAggregatedData --> PriceSeries : contains
    PriceSeries --> PricePoint : contains

    class aggregateBrazilData {
        <<function>>
        +Promise~BrazilAggregatedData~ execute()
    }

    class extractFaoProducerPriceUsd {
        <<function>>
        +PriceSeries[] execute(tables)
    }
    class extractFaoProducerPriceIndex {
        <<function>>
        +PriceSeries[] execute(tables)
    }
    class extractComtradeBeefExport {
        <<function>>
        +PriceSeries[] execute(tables)
    }
    class extractComtradeBeefImport {
        <<function>>
        +PriceSeries[] execute(tables)
    }
    class extractComtradeBeefNetExport {
        <<function>>
        +PricePoint[] execute(tables)
    }

    aggregateBrazilData --> extractFaoProducerPriceUsd : calls
    aggregateBrazilData --> extractFaoProducerPriceIndex : calls
    aggregateBrazilData --> extractComtradeBeefExport : calls
    aggregateBrazilData --> extractComtradeBeefImport : calls
    aggregateBrazilData --> extractComtradeBeefNetExport : calls

    class BrazilDashboard {
        +DataLoadState~BrazilAggregatedData~ state
        +loadData()
        +computed chartA1Option
        +computed chartA2Option
        +computed chartA3Option
        +computed chartA4Option
        +computed chartA5Option
    }

    BrazilDashboard --> aggregateBrazilData : uses
    BrazilDashboard --> BrazilAggregatedData : renders

    class buildMultiLineChart {
        <<function>>
        +EChartsCoreOption execute(PriceSeries[], title?, meta?)
    }
    class buildStackedLineChart {
        <<function>>
        +EChartsCoreOption execute(PriceSeries[], title?, meta?, yMin?, yMax?)
    }
    class buildAreaChart {
        <<function>>
        +EChartsCoreOption execute(PricePoint[], title?, color?, meta?)
    }

    BrazilDashboard --> buildMultiLineChart : A1, A2
    BrazilDashboard --> buildStackedLineChart : A3, A4
    BrazilDashboard --> buildAreaChart : A5
```

---

### 4. 程序调用流程

#### 4.1 完整数据加载与渲染时序

```mermaid
sequenceDiagram
    participant User as 用户
    participant BD as BrazilDashboard.vue
    participant Agg as aggregateBrazilData()
    participant API as getSourceTables / getTableData
    participant FAO as cattle_fao.db
    participant CT as cattle_comtrade.db
    participant Ext as extract*()
    participant Builder as echarts-builder

    User->>BD: 打开巴西 Tab
    BD->>BD: onMounted() → loadData()
    BD->>Agg: aggregateBrazilData()
    
    Note over Agg: Step 1: 加载巴西本国表
    Agg->>API: getSourceTables('brazil')
    API-->>Agg: table list
    
    loop 每个需要的本国表
        Agg->>API: getTableData('brazil', table, page, 500)
        API-->>Agg: columns + rows
    end
    
    Note over Agg: Step 2: 加载跨国源（新增）
    Agg->>API: getSourceTables('fao')
    API-->>Agg: table list
    Agg->>API: getTableData('fao', 'fao_prices', ...)
    API->>FAO: SELECT * FROM fao_prices WHERE area='Brazil'
    FAO-->>API: rows
    API-->>Agg: columns + rows
    
    Agg->>API: getSourceTables('comtrade')
    API-->>Agg: table list
    Agg->>API: getTableData('comtrade', 'comtrade_trade', ...)
    API->>CT: SELECT * FROM comtrade_trade WHERE reporter_code=76
    CT-->>API: rows
    API-->>Agg: columns + rows
    
    Note over Agg: Step 3: 调用 extract 函数
    Agg->>Ext: extractFaoProducerPriceUsd(allTables)
    Ext-->>Agg: PriceSeries[] (3 series, USD)
    Agg->>Ext: extractFaoProducerPriceIndex(allTables)
    Ext-->>Agg: PriceSeries[] (5 series, PPI)
    Agg->>Ext: extractComtradeBeefExport(allTables)
    Ext-->>Agg: PriceSeries[] (5 HS codes, stacked)
    Agg->>Ext: extractComtradeBeefImport(allTables)
    Ext-->>Agg: PriceSeries[] (5 HS codes, stacked)
    Agg->>Ext: extractComtradeBeefNetExport(allTables)
    Ext-->>Agg: PricePoint[] (1 series)
    
    Agg-->>BD: BrazilAggregatedData (含 5 个新字段)
    
    Note over BD: Step 4: computed 构建 ECharts option
    BD->>Builder: buildMultiLineChart(data.faoProducerPriceUsd, title, meta)
    Builder-->>BD: EChartsCoreOption (A1)
    BD->>Builder: buildMultiLineChart(data.faoProducerPriceIndex, title, meta)
    Builder-->>BD: EChartsCoreOption (A2)
    BD->>Builder: buildStackedLineChart(data.comtradeBeefExportStacked, title, meta)
    Builder-->>BD: EChartsCoreOption (A3)
    BD->>Builder: buildStackedLineChart(data.comtradeBeefImportStacked, title, meta)
    Builder-->>BD: EChartsCoreOption (A4)
    BD->>Builder: buildAreaChart(data.comtradeBeefNetExport, title, color, meta)
    Builder-->>BD: EChartsCoreOption (A5)
    
    BD->>User: 渲染 5 张图表
```

#### 4.2 extractFaoProducerPriceUsd 内部流程

```mermaid
sequenceDiagram
    participant Func as extractFaoProducerPriceUsd
    participant Tbl as tables['cattle_fao__fao_prices']
    
    Func->>Tbl: 获取 fao_prices 表数据
    Note over Func: 过滤条件:
    Note over Func: element='Producer Price (USD/tonne)'
    Note over Func: item IN FAO_BEEF_ITEMS_USD
    
    loop 每个 item
        Func->>Func: 按 item 分组
        Func->>Func: 按 year 排序
        Func->>Func: 构建 PriceSeries { name: item, data: [{date, value}], unit: 'USD/tonne', frequency: '年度', source: 'FAO' }
    end
    
    Func-->>Func: 返回 PriceSeries[] (3 items)
```

#### 4.3 extractComtradeBeefExport 内部流程

```mermaid
sequenceDiagram
    participant Func as extractComtradeBeefExport
    participant Tbl as tables['cattle_comtrade__comtrade_trade']
    
    Func->>Tbl: 获取 comtrade_trade 表数据
    Note over Func: 过滤条件:
    Note over Func: flow='X' (出口)
    Note over Func: hs_code IN BEEF_HS_CODES
    
    loop 每个 hs_code
        Func->>Func: 按 hs_code 分组
        Func->>Func: 按 year 汇总 value_usd
        Func->>Func: 按 year 排序
        Func->>Func: 构建 PriceSeries { name: hs_code, data: [{year, total_usd}], unit: 'USD', frequency: '年度', source: 'UN Comtrade' }
    end
    
    Func-->>Func: 返回 PriceSeries[] (最多 5 条)
```

---

### 5. 待明确事项

| # | 问题 | 当前假设 |
|---|------|----------|
| 1 | **FAO USD 价格图商品数**：PRD 说"4 商品"，但 DB 中仅 3 个 item 有 USD 数据（`Meat of cattle with the bone, fresh or chilled`、`Meat of cattle with the bone, fresh or chilled (biological)`、`Raw milk of cattle`）。`Livestock` 和 `Meat, Total` 仅有 PPI 无 USD。 | A1 图用 3 条线（实际有 USD 数据的 3 个 item），A2 图用 5 条线（所有有 PPI 数据的 item）。如产品确认需要恰好 4 条，需补充数据采集。 |
| 2 | **FAO item 中文名映射**：DB 中的 item 是英文名，图表 legend 是否需要用中文？ | 使用英文原名作为 series name（与项目现有模式一致）。如需中文，建议在 `COUNTRY_META_MAP` 中添加映射表。 |
| 3 | **COMTRADE HS code 名称**：图表 legend 显示 HS 编码（如 "0102"）还是 HS 名称（如 "活牛"）？ | 使用 `hs_name` 字段（中文名），如该字段为空则回退到 `hs_code`。DB 中有 `hs_name` 字段但编码为乱码，需在数据清洗层处理或直接用 HS 编码。由于 DB 中 `hs_name` 存在编码问题，**使用 HS 编码作为 series name**。 |
| 4 | **aggregateBrazilData 跨源加载**：当前 `aggregateBrazilData()` 只加载巴西本国表。新增 FAO/COMTRADE 跨源数据需要改造函数，增加跨国源加载逻辑。是否复用 `fetchCrossSourceData` 模式？ | 复用 `fetchCrossSourceData` 模式，但针对 Brazil 专属场景简化：直接加载 `fao/fao_prices` 和 `comtrade/comtrade_trade` 两张表，按 `area='Brazil'` / `reporter_code=76` 过滤。 |
| 5 | **COMTRADE 过滤方式**：DB 中 `reporter_name` 存在编码问题（中文显示乱码），应使用 `reporter_code=76` 替代 `reporter_name='巴西'`。 | 使用 `reporter_code=76`（巴西 UN 代码）过滤。 |

---

## Part B: 任务分解

### 6. 所需依赖包

本次改动不新增任何第三方依赖，完全复用现有技术栈：

```
- vue@^3.x: 前端框架（现有）
- echarts@^5.x: 图表库（现有）
- element-plus@^2.x: UI 组件库（现有）
- typescript@^5.x: 类型系统（现有）
```

### 7. 任务列表（按依赖排序）

| Task ID | 任务名称 | 源文件 | 依赖 | 优先级 |
|---------|----------|--------|------|--------|
| **T01** | **OWID 引用清除 + 类型扩展** | `src/types/cattle-global.ts`（修改）、`src/utils/cattle-global/country-aggregator.ts`（修改）、`src/api/market/cattle-global.ts`（确认） | 无 | P0 |
| **T02** | **FAO + COMTRADE 数据提取函数** | `src/utils/cattle-global/country-aggregator.ts`（修改） | T01 | P0 |
| **T03** | **BrazilDashboard 上游-国际板块 UI** | `src/views/market-analysis/cattle-global/components/BrazilDashboard.vue`（修改） | T02 | P0 |

#### T01 详细说明：OWID 引用清除 + 类型扩展

**包含的子任务：**

1. **`country-aggregator.ts` — 删除 `CROSS_SOURCE_FILTERS` 中 7 国的 owid 配置**（14 条）
   - 每个国家（brazil/argentina/uruguay/usa/canada/australia/new_zealand）各删除 2 条：
     - `{ sourceDb: 'owid', tableName: 'owid_beef_production', ... }`
     - `{ sourceDb: 'owid', tableName: 'owid_cattle_stocks', ... }`
   - 保留 comtrade 和 fao 的配置不变

2. **`country-aggregator.ts` — 修改 `COUNTRY_META_MAP`**
   - 7 国的 `inventory.source`: `'OWID'` → `'FAO'`
   - 7 国的 `production.source`: `'OWID'` → `'FAO'`

3. **`src/api/market/cattle-global.ts` — 确认 `DEPRECATED_SOURCES` 已含 `'owid'`**
   - 当前已包含，无需修改，仅确认

4. **`src/types/cattle-global.ts` — `BrazilAggregatedData` 新增 5 个字段**
   ```typescript
   faoProducerPriceUsd: PriceSeries[]
   faoProducerPriceIndex: PriceSeries[]
   comtradeBeefExportStacked: PriceSeries[]
   comtradeBeefImportStacked: PriceSeries[]
   comtradeBeefNetExport: PricePoint[]
   ```

#### T02 详细说明：FAO + COMTRADE 数据提取函数

**包含的子任务：**

1. **新增常量定义**（在文件顶部，`COUNTRY_DB_MAP` 附近）：
   - `BEEF_HS_CODES` — 5 个 HS 编码数组
   - `FAO_BEEF_ITEMS_USD` — 3 个有 USD 数据的 item
   - `FAO_BEEF_ITEMS_PPI` — 5 个有 PPI 数据的 item

2. **改造 `aggregateBrazilData()`**：
   - 在现有本国表加载后，新增跨国源加载（FAO + COMTRADE）
   - 使用 `fetchAllPages('fao', 'fao_prices')` 并按 `area='Brazil'` 过滤
   - 使用 `fetchAllPages('comtrade', 'comtrade_trade')` 并按 `reporter_code=76` 过滤
   - 将跨国数据合并到 `allTables`（key 格式：`cattle_fao__fao_prices`、`cattle_comtrade__comtrade_trade`）
   - 在 return 对象中新增 5 个字段的调用

3. **新增 5 个 extract 函数**：
   - `extractFaoProducerPriceUsd()` — 按 `element='Producer Price (USD/tonne)'` + `item IN FAO_BEEF_ITEMS_USD` 过滤，按 item 分组生成 PriceSeries[]
   - `extractFaoProducerPriceIndex()` — 按 `element='Producer Price Index (2014-2016 = 100)'` + `item IN FAO_BEEF_ITEMS_PPI` 过滤，按 item 分组生成 PriceSeries[]
   - `extractComtradeBeefExport()` — 按 `flow='X'` + `hs_code IN BEEF_HS_CODES` 过滤，按 hs_code 分组，按 year 汇总 value_usd，生成 PriceSeries[]
   - `extractComtradeBeefImport()` — 同上但 `flow='M'`
   - `extractComtradeBeefNetExport()` — 按 year 汇总出口总额 - 进口总额，生成单系列 PricePoint[]

#### T03 详细说明：BrazilDashboard 上游-国际板块 UI

**包含的子任务：**

1. **新增 `upstream` chainOpen 状态**（默认展开）

2. **新增 5 个 computed 属性**：
   - `chartA1Option` → `buildMultiLineChart(data.faoProducerPriceUsd, ...)`
   - `chartA2Option` → `buildMultiLineChart(data.faoProducerPriceIndex, ...)`
   - `chartA3Option` → `buildStackedLineChart(data.comtradeBeefExportStacked, ...)`
   - `chartA4Option` → `buildStackedLineChart(data.comtradeBeefImportStacked, ...)`
   - `chartA5Option` → `buildAreaChart(data.comtradeBeefNetExport, ...)`

3. **更新 `hasAnyChart` computed** — 加入 5 个新字段的非空判断

4. **更新 `upstreamChartCount` computed** — 新增上游图表计数

5. **在模板中新增 "上游-国际" ChainSection**（放在"中游"上方）：
   - A1: FAO 牛肉产业生产者价格 (USD/tonne) — `meta={ frequency: '年度', source: 'FAO', unit: 'USD/tonne' }`
   - A2: FAO 牛肉产业生产者价格指数 (PPI) — `meta={ frequency: '年度', source: 'FAO', unit: 'PPI(2014-2016=100)' }`
   - A3: 巴西牛肉相关品类出口金额 — `meta={ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }`
   - A4: 巴西牛肉相关品类进口金额 — `meta={ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }`
   - A5: 巴西牛肉贸易差额(净出口) — `meta={ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }`

### 8. 共享知识（跨文件约定）

```
## 常量定义

### HS 编码（牛肉相关，5 个）
const BEEF_HS_CODES = ['0102', '0201', '0202', '0206', '160250']
// 0102=活牛, 0201=鲜冷牛肉, 0202=冻牛肉, 0206=牛杂碎, 160250=牛肉制品

### FAO item 精确值（与 DB 中 fao_prices.item 字段完全一致）
// 有 USD 价格数据的 item（3 个）
const FAO_BEEF_ITEMS_USD = [
  'Meat of cattle with the bone, fresh or chilled',
  'Meat of cattle with the bone, fresh or chilled (biological)',
  'Raw milk of cattle',
]

// 有 PPI 指数数据的 item（5 个，包含上面 3 个 + 2 个仅 PPI 的）
const FAO_BEEF_ITEMS_PPI = [
  'Meat of cattle with the bone, fresh or chilled',
  'Meat of cattle with the bone, fresh or chilled (biological)',
  'Raw milk of cattle',
  'Livestock',
  'Meat, Total',
]

### FAO element 过滤值
// USD 价格: element = 'Producer Price (USD/tonne)'
// PPI 指数:  element = 'Producer Price Index (2014-2016 = 100)'

### COMTRADE 过滤
// 巴西: reporter_code = 76（UN Comtrade 国家代码）
// 出口: flow = 'X'
// 进口: flow = 'M'
// HS 编码过滤: hs_code IN BEEF_HS_CODES

### 数据频率
// FAO 价格: 年度（year 字段）
// COMTRADE: 年度（year 字段）

### 图表 meta 规范
// 所有 ChartTableCard 的 meta 属性格式: { frequency, source, unit }
// frequency: '年度'
// source: 'FAO' | 'UN Comtrade'
// unit: 'USD/tonne' | 'PPI(2014-2016=100)' | 'USD'

### 跨国源表 key 命名规范
// FAO:  'cattle_fao__fao_prices'
// COMTRADE: 'cattle_comtrade__comtrade_trade'

### 编码约定
// 不新增 echarts builder 函数，复用 buildMultiLineChart / buildStackedLineChart / buildAreaChart
// PriceSeries.frequency 统一填 '年度'
// PriceSeries.source 统一填 'FAO' 或 'UN Comtrade'
// OWID→FAO 回退逻辑（aggregateCountryData 中）不修改
// crawler-manage.ts 中 OWID 采集配置保留标记 deprecated，不修改
```

### 9. 任务依赖图

```mermaid
graph TD
    T01["T01: OWID 引用清除 + 类型扩展<br/>src/types/cattle-global.ts<br/>src/utils/cattle-global/country-aggregator.ts<br/>src/api/market/cattle-global.ts"]
    T02["T02: FAO + COMTRADE 数据提取函数<br/>src/utils/cattle-global/country-aggregator.ts"]
    T03["T03: BrazilDashboard 上游-国际板块 UI<br/>src/views/.../BrazilDashboard.vue"]
    
    T01 --> T02
    T02 --> T03
    
    style T01 fill:#4CAF50,color:#fff
    style T02 fill:#2196F3,color:#fff
    style T03 fill:#FF9800,color:#fff
```

---

## 附录：DB 查询原始结果

### FAO prices — Brazil cattle items

```
item: Meat of cattle with the bone, fresh or chilled
  elements: [Producer Price (LCU/tonne), Producer Price (SLC/tonne), Producer Price (USD/tonne), Producer Price Index (2014-2016 = 100)]

item: Meat of cattle with the bone, fresh or chilled (biological)
  elements: [Producer Price (LCU/tonne), Producer Price (SLC/tonne), Producer Price (USD/tonne), Producer Price Index (2014-2016 = 100)]

item: Raw milk of cattle
  elements: [Producer Price (LCU/tonne), Producer Price (SLC/tonne), Producer Price (USD/tonne), Producer Price Index (2014-2016 = 100)]

item: Livestock
  elements: [Producer Price Index (2014-2016 = 100)]  ← 仅 PPI

item: Meat, Total
  elements: [Producer Price Index (2014-2016 = 100)]  ← 仅 PPI
```

### COMTRADE — Brazil (reporter_code=76)

```
HS codes: 0102, 0201, 0202, 0206, 0401, 0402, 0405, 0406, 051110, 160250, 4101
Flows: X (出口), M (进口)
```
