# Cattle Global 数据可视化图表方案 — 系统架构设计

> **Architect**: Bob  
> **日期**: 2025-07-15  
> **技术栈**: Vite + Vue 3 + TypeScript + ECharts + Element Plus + Tailwind CSS

---

## Part A: System Design

### 1. Implementation Approach

#### 1.1 核心技术挑战

| 挑战 | 说明 | 策略 |
| --- | --- | --- |
| **异构表结构** | 14 个源 280+ 张表，schema 完全不同（宽表/长表、date/period/year 混合） | 通用数据适配层，基于 schema API 的列元数据自动识别时间列+数值列 |
| **大数据量性能** | usa nass_cattle_data 423K 行直接加载到前端会卡顿 | 后端聚合端点 + 前端采样兜底 |
| **复用现有组件** | LazyChart/ChartTableCard/ChartSection 需无缝集成 | 适配层输出 ECharts option 格式，直接对接现有组件 props |
| **多源对比** | 不同源的表结构/时间粒度/指标名完全不同 | 独立对比看板，每个源独立渲染，不做强制统一指标 |

#### 1.2 框架与库选型

| 层级 | 选择 | 理由 |
| --- | --- | --- |
| **前端框架** | Vue 3 + Composition API + `<script setup>` | 复用现有项目 |
| **图表库** | ECharts 5（已集成 `@/plugins/echarts`） | 复用现有 `LazyChart.vue` 生态 |
| **UI 组件** | Element Plus（ElDialog/ElTable/ElButton） | 复用 `ChartTableCard.vue` |
| **样式** | Tailwind CSS + SCSS（Scoped） | 复用现有 |
| **路由** | Vue Router（现有 `market-analysis` 模块） | 新增子路由 |
| **HTTP** | `authFetch` + `createRawApi`（现有 `api-base.ts`） | 保持项目一致性 |
| **新增依赖** | **无** — 全部复用现有 | 零额外 npm 包 |

#### 1.3 架构模式

```
┌─────────────────────────────────────────────────────────────────┐
│                        Presentation Layer                        │
│  CattleGlobalOverview.vue    SourceDetailDrawer.vue             │
│  ComparisonDashboard.vue    SourceCard.vue                      │
├─────────────────────────────────────────────────────────────────┤
│                    Existing Reusable Components                  │
│  LazyChart.vue  ←  ChartTableCard.vue  ←  ChartSection.vue     │
├─────────────────────────────────────────────────────────────────┤
│                     Data Adapter Layer (NEW)                     │
│  schema-analyzer.ts  →  echarts-builder.ts  →  table-extractor.ts│
├─────────────────────────────────────────────────────────────────┤
│                        API Layer (NEW)                           │
│  cattle-global.ts  (createRawApi + authFetch)                   │
├─────────────────────────────────────────────────────────────────┤
│                        Backend API                                │
│  /api/v1/cattle-global/*                                         │
└─────────────────────────────────────────────────────────────────┘
```

**核心设计原则**：

- **适配层是纯函数** — 输入 schema + rows，输出 ECharts option，无副作用、可测试
- **不修改任何现有组件** — LazyChart / ChartTableCard / ChartSection 零改动
- **数据流单向** — API → 适配层 → ECharts option → 组件渲染

---

### 2. File List

```
src/
├── api/
│   └── market/
│       └── cattle-global.ts              # [NEW] Cattle Global 数据 API 层
├── views/
│   └── market-analysis/
│       └── cattle-global/                # [NEW] 新目录
│           ├── index.vue                 # [NEW] 数据源总览页（入口）
│           ├── SourceDetail.vue          # [NEW] 单源钻取详情页
│           ├── ComparisonDashboard.vue   # [NEW] 多源对比看板
│           └── components/
│               ├── SourceCard.vue        # [NEW] 数据源卡片（含点击跳转）
│               ├── ChartGrid.vue         # [NEW] 图表网格容器（2列布局）
│               ├── SourceStatsBar.vue    # [NEW] 源统计信息条
│               └── CompareCard.vue       # [NEW] 对比卡片（单源在对比看板中的展示）
├── utils/
│   └── cattle-global/                    # [NEW] 数据适配层
│       ├── schema-analyzer.ts            # [NEW] Schema 分析器：识别时间列+数值列
│       ├── echarts-builder.ts            # [NEW] ECharts option 构造器
│       └── table-extractor.ts            # [NEW] 从 ECharts option 提取表格数据
└── router/
    └── modules/
        └── market-analysis.ts            # [MODIFY] 新增 cattle-global 路由
```

**总计**: 11 个新文件 + 1 个修改文件

---

### 3. Data Structures and Interfaces

```mermaid
classDiagram
    direction TB

    %% ── API Types ──
    class SourceInfo {
        +String source
        +String displayName
        +Int tableCount
        +Int totalRows
        +String lastFetched
        +String group
        +String[] badges
    }

    class TableMeta {
        +String source
        +String table
        +Int rowCount
        +ColumnDef[] columns
    }

    class ColumnDef {
        +String name
        +String type
        +String dtype
    }

    class QueryResult {
        +ColumnDef[] columns
        +Any[][] rows
        +Int total
        +Int page
        +Int pageSize
    }

    class AggregatedPoint {
        +String date
        +Any value
    }

    %% ── Adapter Types ──
    class SchemaAnalysis {
        +String timeColumn
        +String[] numericColumns
        +String[] textColumns
        +String timeFormat
        +String timeGranularity
    }

    class EChartsBuilder {
        +buildLineOption(analysis, rows, title) EChartsCoreOption
        +buildBarOption(analysis, rows, title) EChartsCoreOption
        +buildOverviewOption(source, charts) EChartsCoreOption
    }

    class SchemaAnalyzer {
        +analyze(columns) SchemaAnalysis
        -detectTimeColumn(columns) String
        -detectNumericColumns(columns) String[]
        -inferGranularity(name, sample) String
    }

    %% ── API Client ──
    class CattleGlobalApi {
        +getSources() SourceInfo[]
        +getSourceTables(source) String[]
        +getTableSchema(source, table) TableMeta
        +getTableData(source, table, page, pageSize) QueryResult
        +getAggregatedData(source, table, granularity) AggregatedPoint[]
    }

    %% ── Vue Components ──
    class CattleGlobalOverview {
        +sources: SourceInfo[]
        +loading: Boolean
        +fetchSources()
        +onSourceClick(source)
    }

    class SourceDetail {
        +source: String
        +tables: String[]
        +activeTable: String
        +chartOptions: Map~String,EChartsCoreOption~
        +fetchTables()
        +onTableSelect(table)
    }

    class ComparisonDashboard {
        +sources: SourceInfo[]
        +comparisonCharts: Map~String,EChartsCoreOption~
        +fetchAllOverview()
    }

    class SourceCard {
        +source: SourceInfo
        +clickable: Boolean
        +emit('click', source)
    }

    class ChartGrid {
        +charts: ChartSlot[]
        +loading: Boolean
    }

    class SourceStatsBar {
        +source: SourceInfo
        +tableCount: Int
        +totalRows: Int
    }

    class CompareCard {
        +source: SourceInfo
        +overviewOption: EChartsCoreOption
        +loading: Boolean
    }

    %% ── Existing Components (Read-Only) ──
    class LazyChart {
        +option: EChartsCoreOption
        +height: Number
        +tableData: {rows, cols}
        +chartEvents: Record
    }

    class ChartTableCard {
        +option: EChartsCoreOption
        +height: Number
        +expandableKey: String
        +breakdownProvider: Function
    }

    class ChartSection {
        +title: String
        +slot: default
    }

    %% ── Relationships ──
    CattleGlobalOverview --> SourceCard : renders
    CattleGlobalOverview --> CattleGlobalApi : calls
    CattleGlobalOverview ..> SourceDetail : navigates to

    SourceDetail --> SourceStatsBar : renders
    SourceDetail --> ChartGrid : renders
    SourceDetail --> CattleGlobalApi : calls
    SourceDetail --> SchemaAnalyzer : uses
    SourceDetail --> EChartsBuilder : uses

    ChartGrid --> ChartSection : wraps
    ChartGrid --> ChartTableCard : wraps
    ChartTableCard --> LazyChart : contains

    ComparisonDashboard --> CompareCard : renders
    ComparisonDashboard --> CattleGlobalApi : calls
    ComparisonDashboard --> SchemaAnalyzer : uses
    ComparisonDashboard --> EChartsBuilder : uses

    CompareCard --> ChartSection : wraps
    CompareCard --> ChartTableCard : wraps

    SchemaAnalyzer ..> SchemaAnalysis : produces
    EChartsBuilder ..> SchemaAnalysis : consumes
    EChartsBuilder ..> QueryResult : consumes

    CattleGlobalApi ..> SourceInfo : returns
    CattleGlobalApi ..> TableMeta : returns
    CattleGlobalApi ..> QueryResult : returns
```

---

### 4. Program Call Flow

#### 4.1 单源钻取流程（P0-1, P0-2, P0-3）

```mermaid
sequenceDiagram
    actor User
    participant Overview as CattleGlobalOverview
    participant Router as Vue Router
    participant Detail as SourceDetail
    participant API as CattleGlobalApi
    participant Analyzer as SchemaAnalyzer
    participant Builder as EChartsBuilder
    participant Card as ChartTableCard
    participant Chart as LazyChart

    User->>Overview: 点击数据源卡片
    Overview->>Router: router.push('/cattle-global/source/{name}')
    Router->>Detail: 挂载 SourceDetail.vue

    Detail->>API: getSourceTables(source)
    API-->>Detail: ["table1", "table2", ...]

    loop 每个关键表（自动选第一个）
        Detail->>API: getTableSchema(source, table)
        API-->>Detail: TableMeta { columns, rowCount }

        Detail->>Analyzer: analyze(columns)
        Analyzer-->>Detail: SchemaAnalysis { timeColumn, numericColumns }

        alt numericColumns.length > 0
            Detail->>API: getTableData(source, table, page=1, pageSize=500)
            API-->>Detail: QueryResult { columns, rows }

            Detail->>Builder: buildLineOption(analysis, rows, table)
            Builder-->>Detail: EChartsCoreOption

            Detail->>Card: :option="chartOption" :height="350"
            Card->>Chart: :option="option"
            Chart->>Chart: IntersectionObserver → initChart → setOption
        else 无可视化列
            Detail->>Detail: 跳过该表（不渲染图表）
        end
    end

    User->>Card: 点击放大按钮
    Card->>Chart: openModal() → 85% 弹窗渲染

    User->>Card: 点击表格切换按钮
    Card->>Card: viewMode = 'table' → ElTable 渲染

    User->>Card: 下载 PNG / CSV
    Card->>Chart: downloadModalImage() / downloadModalCSV()
```

#### 4.2 多源对比看板流程（P0-4）

```mermaid
sequenceDiagram
    actor User
    participant Dashboard as ComparisonDashboard
    participant API as CattleGlobalApi
    participant Analyzer as SchemaAnalyzer
    participant Builder as EChartsBuilder
    participant CompareCard as CompareCard
    participant Card as ChartTableCard

    User->>Dashboard: 导航到 /cattle-global/comparison
    Dashboard->>API: getSources()
    API-->>Dashboard: SourceInfo[]

    Dashboard->>Dashboard: 按 group 分组（core/climate/import）

    loop 每个数据源
        Dashboard->>API: getSourceTables(source)
        API-->>Dashboard: String[]

        Dashboard->>Dashboard: 选择代表性表（第一个有 date+数值 的表）

        Dashboard->>API: getTableSchema(source, representativeTable)
        API-->>Dashboard: TableMeta

        Dashboard->>Analyzer: analyze(columns)
        Analyzer-->>Dashboard: SchemaAnalysis

        Dashboard->>API: getAggregatedData(source, table, 'month')
        API-->>Dashboard: AggregatedPoint[]

        Dashboard->>Builder: buildOverviewOption(source, points)
        Builder-->>Dashboard: EChartsCoreOption

        Dashboard->>CompareCard: :overviewOption="option"
        CompareCard->>Card: :option="option"
    end
```

---

### 5. Anything UNCLEAR

| # | 问题 | 假设/决策 |
| --- | --- | --- |
| 1 | **后端 API 是否已存在**？PRD 提到 `GET /api/v1/cattle-global/data/{source}/{table}`，但未确认后端是否已实现 | **假设后端 API 已在开发中**。前端 API 层按 PRD 中约定的端点设计。如果后端尚未就绪，需要与后端对齐。 |
| 2 | **路由位置**：PRD 提到两个候选 — 爬虫控制台下 vs 行情分析下 | **选择行情分析模块**（`/market-analysis/cattle-global`），因为这是数据分析功能而非系统管理功能。在 CattleGlobalPanel 中增加"查看图表"入口链接。 |
| 3 | **大数据量表的聚合策略**：usa nass_cattle_data 423K 行，前端无法全量加载 | 设计聚合端点 `GET /api/v1/cattle-global/data/{source}/{table}/aggregated?granularity=month`，后端按月/周聚合后返回。前端在 rowCount > 5000 时自动切换为聚合模式。 |
| 4 | **关键表自动选择逻辑**：哪些表值得做图表？ | schema-analyzer 自动过滤：必须有 1 个时间列 + 至少 1 个数值列。对于纯文本表（如 comtrade 元数据表），标记为不可视化。 |
| 5 | **与现有 CattleGlobalPanel 的关系** | **并行增强** — CattleGlobalPanel 保持不变（爬虫管理），在卡片上新增"查看图表"按钮，点击跳转到新页面。不修改现有爬虫控制台核心逻辑。 |
| 6 | **多源对比看板中的"统一指标"** | 不做强制统一。每个源展示其代表性表的概览图，按源分组排列。用户自行对比。后续 P2 可做指标映射。 |

---

## Part B: Task Decomposition

### 6. Required Packages

```
无新增依赖 — 全部复用现有项目依赖：
- vue@^3.x (已安装)
- vue-router@^4.x (已安装)
- echarts@^5.x (已安装，@/plugins/echarts)
- element-plus (已安装)
- tailwindcss (已安装)
- dayjs (已安装)
- @/utils/http/api-base (已存在)
- @/utils/http/auth-fetch (已存在)
```

### 7. Task List

#### T01: 数据适配层 + API 层

| 项 | 内容 |
| --- | --- |
| **Task ID** | T01 |
| **Task Name** | 数据适配层 + API 层 |
| **Source Files** | `src/utils/cattle-global/schema-analyzer.ts`, `src/utils/cattle-global/echarts-builder.ts`, `src/utils/cattle-global/table-extractor.ts`, `src/api/market/cattle-global.ts` |
| **Dependencies** | 无 |
| **Priority** | P0 |

**详细说明**：

- `schema-analyzer.ts`：纯函数模块，输入 `ColumnDef[]`，输出 `SchemaAnalysis`（识别时间列规则：列名含 date/time/period/year/month/refdate/data，类型为 TEXT/INTEGER；识别数值列规则：类型为 REAL/INTEGER/FLOAT 且非时间列）
- `echarts-builder.ts`：纯函数模块，输入 `SchemaAnalysis` + rows，输出 `EChartsCoreOption`（支持 line/bar 两种图表类型，自动处理日期排序、缺失值、系列命名）
- `table-extractor.ts`：从 ECharts option 反向提取 `{ rows, cols }` 供 ChartTableCard 的表格视图使用
- `cattle-global.ts`：API 层，封装 5 个端点（getSources, getSourceTables, getTableSchema, getTableData, getAggregatedData），使用 `createRawApi(API_PREFIX.CATTLE_GLOBAL)`

#### T02: 路由配置 + 入口页面

| 项 | 内容 |
| --- | --- |
| **Task ID** | T02 |
| **Task Name** | 路由配置 + 数据源总览页 |
| **Source Files** | `src/router/modules/market-analysis.ts` [MODIFY], `src/views/market-analysis/cattle-global/index.vue`, `src/views/market-analysis/cattle-global/components/SourceCard.vue`, `src/views/market-analysis/cattle-global/components/SourceStatsBar.vue` |
| **Dependencies** | T01 |
| **Priority** | P0 |

**详细说明**：

- 在 `market-analysis.ts` 中新增 `cattle-global` 路由（`/market-analysis/cattle-global`），包含 3 个子路由：`index`（总览）、`source/:name`（单源详情）、`comparison`（多源对比）
- `index.vue`：总览页，调用 `getSources()` 获取 14 个源列表，按 group 分组折叠展示（复用 CattleGlobalPanel 的分组逻辑），每个源用 SourceCard 渲染
- `SourceCard.vue`：卡片组件，显示源名、表数、行数、分组标签，点击跳转到单源详情页
- `SourceStatsBar.vue`：顶部统计条，显示总源数、总表数、总行数、最后更新时间

#### T03: 单源钻取详情页

| 项 | 内容 |
| --- | --- |
| **Task ID** | T03 |
| **Task Name** | 单源钻取详情页 |
| **Source Files** | `src/views/market-analysis/cattle-global/SourceDetail.vue`, `src/views/market-analysis/cattle-global/components/ChartGrid.vue` |
| **Dependencies** | T01, T02 |
| **Priority** | P0 |

**详细说明**：

- `SourceDetail.vue`：根据路由参数 `source` 加载该源所有表，调用 `getTableSchema` + `schema-analyzer` 筛选可可视化表，逐表调用 `getTableData` + `echarts-builder` 生成 ECharts option，通过 ChartGrid 以 2 列网格渲染
- 每个图表包裹在 `ChartTableCard` 中（复用现有），自动获得图表↔表格切换 + 放大 + 下载 PNG/CSV 四件套
- 顶部展示 SourceStatsBar（源统计信息）
- 自动处理：大数据量表（rowCount > 5000）使用聚合端点；无可视化列的表跳过
- `ChartGrid.vue`：2 列响应式网格容器，接收 chart 配置列表，逐个渲染 ChartSection + ChartTableCard + LazyChart

#### T04: 多源对比看板

| 项 | 内容 |
| --- | --- |
| **Task ID** | T04 |
| **Task Name** | 多源对比看板 |
| **Source Files** | `src/views/market-analysis/cattle-global/ComparisonDashboard.vue`, `src/views/market-analysis/cattle-global/components/CompareCard.vue` |
| **Dependencies** | T01, T02 |
| **Priority** | P0 |

**详细说明**：

- `ComparisonDashboard.vue`：独立页面，顶部统计概览卡片（14 源汇总），中部按分组（核心数据/气候数据/批量导入）折叠展示各源对比图
- 每个源自动选择代表性表（第一个有 date+数值列的表），使用聚合端点获取月度汇总数据，渲染为小尺寸概览图
- `CompareCard.vue`：对比卡片，包含源名称 + 核心指标数 + 概览图表（小尺寸 LazyChart），点击可跳转到该源的单源钻取页
- 布局：3 列网格，每列一个 CompareCard

#### T05: 入口集成 + CattleGlobalPanel 联动

| 项 | 内容 |
| --- | --- |
| **Task ID** | T05 |
| **Task Name** | 入口集成 + CattleGlobalPanel 联动 |
| **Source Files** | `src/views/system/crawler-console/CattleGlobalPanel.vue` [MODIFY], `src/views/system/crawler-console/components/CattleGlobalCard.vue` [MODIFY], `src/router/modules/market-analysis.ts` [MODIFY] |
| **Dependencies** | T02, T03, T04 |
| **Priority** | P0 |

**详细说明**：

- 在 `CattleGlobalCard.vue` 的按钮行增加"查看图表"按钮（仅 DDD 模式且 tableCount > 0 时显示），点击跳转到 `/market-analysis/cattle-global/source/{sourceName}`
- 在 `CattleGlobalPanel.vue` 头部增加"全球肉牛"按钮，跳转到 `/market-analysis/cattle-global`
- 在 `market-analysis.ts` 路由 meta 中配置菜单图标和标题（`menus.marketAnalysis.cattleGlobal`）
- 确保面包屑导航正确、页面 keepAlive 配置合理

---

### 8. Shared Knowledge

```
## API 约定
- 所有 API 响应格式: { data: T, error: string | null }
- API 前缀: /api/v1/cattle-global（需在 app.config.ts 中新增 API_PREFIX.CATTLE_GLOBAL）
- 分页参数: page (从1开始), pageSize (默认500)
- 日期格式: ISO 8601 (YYYY-MM-DD 或 YYYY-MM-DD HH:mm:ss)

## 数据适配层约定
- schema-analyzer 是纯函数，不依赖 Vue 响应式
- echarts-builder 输出标准 EChartsCoreOption，兼容 LazyChart props
- 时间列识别优先级: date > period > refdate > data > year+month组合 > 第一列TEXT类型
- 数值列排除: id, index, rowid, 以及被识别为时间列的列

## 组件约定
- 所有新组件使用 <script setup lang="ts">
- 样式使用 scoped SCSS
- 使用 defineOptions({ name: '...' }) 声明组件名
- 错误处理: try/catch + ElMessage.error（用户可见错误）/ logger.error（开发日志）

## 路由约定
- 路径: /market-analysis/cattle-global
- 子路由: index (总览), source/:name (单源), comparison (对比)
- 权限: roles: ['R_SUPER', 'R_ADMIN']
- keepAlive: true（总览和对比页）

## 大数据量表处理
- rowCount > 5000: 自动使用聚合端点 getAggregatedData(granularity='month')
- rowCount <= 5000: 使用 getTableData 获取全量数据
- 聚合粒度自动推断: 日数据→月聚合, 周数据→月聚合, 月数据→原样, 年数据→原样
```

---

### 9. Task Dependency Graph

```mermaid
graph TD
    T01["T01: 数据适配层 + API 层<br/>(schema-analyzer, echarts-builder,<br/>table-extractor, cattle-global.ts)"]
    T02["T02: 路由配置 + 总览页<br/>(market-analysis.ts, index.vue,<br/>SourceCard, SourceStatsBar)"]
    T03["T03: 单源钻取详情页<br/>(SourceDetail.vue,<br/>ChartGrid.vue)"]
    T04["T04: 多源对比看板<br/>(ComparisonDashboard.vue,<br/>CompareCard.vue)"]
    T05["T05: 入口集成 + 联动<br/>(CattleGlobalPanel,<br/>CattleGlobalCard, 路由)"]

    T01 --> T02
    T01 --> T03
    T01 --> T04
    T02 --> T03
    T02 --> T04
    T02 --> T05
    T03 --> T05
    T04 --> T05
```

**任务执行顺序建议**：T01 → T02 → (T03 ∥ T04) → T05

T03 和 T04 可以并行开发，因为它们都只依赖 T01 和 T02，互不依赖。

---

## 附录: 关键设计决策记录

### A. 为什么不做"统一指标映射"？

14 个源的表结构完全不同，强行抽象"屠宰量""出口量""价格指数"需要大量人工标注和映射表。当前阶段（P0）采用"各源独立展示"策略，用户在对比看板中查看各源的代表性概览图即可。P2 可引入指标映射配置。

### B. 为什么后端聚合端点而非前端采样？

usa nass_cattle_data 423K 行 ≈ 10MB JSON，网络传输 + 前端解析 + ECharts 渲染均会严重卡顿。后端按月聚合可压缩到 ~500 个数据点，体积缩小 1000 倍。前端仅在 rowCount ≤ 5000 时全量加载。

### C. 为什么新增 API_PREFIX 而非复用现有？

Cattle Global 数据有独立的 API 前缀 `/api/v1/cattle-global`，与现有的 `/api/v1/crawler` 和 `/api/v1/macro-analysis` 职责不同。需要新增 `API_PREFIX.CATTLE_GLOBAL = '/api/v1/cattle-global'`。
