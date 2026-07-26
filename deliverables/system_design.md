# Cattle Global — 系统架构设计（合集）

> **Architect**: Bob | **日期**: 2025-07-25（合并版）  
> **技术栈**: Vite + Vue 3 + TypeScript + ECharts + Element Plus + Tailwind CSS + FastAPI + SQLite

---

> 本文档为 Cattle Global 项目各子系统的系统架构设计合集，合并自以下独立设计文档：
> - 原 `deliverables/system_design.md` — 数据可视化图表方案（Part A）
> - 原 `docs/system_design.md` — 阿根廷数据源修复与增强（Part B）
> - 原 `deliverables/legacy/system_design.md` — 巴西 Dashboard 上游-国际板块（Part C）
>
> 另有独立文档：`backend/src/apps/crawler/cattle_global/docs/system_design.md` — MLA Statistics API v2 升级（澳大利亚），因与后端代码同目录存放，未纳入本合集。

---

## Part A: 数据可视化图表方案

> 原文档：`deliverables/system_design.md` | 日期：2025-07-15

### A.1 Implementation Approach

#### A.1.1 核心技术挑战

| 挑战 | 说明 | 策略 |
| --- | --- | --- |
| **异构表结构** | 14 个源 280+ 张表，schema 完全不同（宽表/长表、date/period/year 混合） | 通用数据适配层，基于 schema API 的列元数据自动识别时间列+数值列 |
| **大数据量性能** | usa nass_cattle_data 423K 行直接加载到前端会卡顿 | 后端聚合端点 + 前端采样兜底 |
| **复用现有组件** | LazyChart/ChartTableCard/ChartSection 需无缝集成 | 适配层输出 ECharts option 格式，直接对接现有组件 props |
| **多源对比** | 不同源的表结构/时间粒度/指标名完全不同 | 独立对比看板，每个源独立渲染，不做强制统一指标 |

#### A.1.2 框架与库选型

| 层级 | 选择 | 理由 |
| --- | --- | --- |
| **前端框架** | Vue 3 + Composition API + `<script setup>` | 复用现有项目 |
| **图表库** | ECharts 5（已集成 `@/plugins/echarts`） | 复用现有 `LazyChart.vue` 生态 |
| **UI 组件** | Element Plus（ElDialog/ElTable/ElButton） | 复用 `ChartTableCard.vue` |
| **样式** | Tailwind CSS + SCSS（Scoped） | 复用现有 |
| **路由** | Vue Router（现有 `market-analysis` 模块） | 新增子路由 |
| **HTTP** | `authFetch` + `createRawApi`（现有 `api-base.ts`） | 保持项目一致性 |
| **新增依赖** | **无** — 全部复用现有 | 零额外 npm 包 |

#### A.1.3 架构模式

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

### A.2 File List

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

### A.3 Data Structures and Interfaces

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

### A.4 Program Call Flow

#### A.4.1 单源钻取流程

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

#### A.4.2 多源对比看板流程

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

### A.5 Anything UNCLEAR

| # | 问题 | 假设/决策 |
| --- | --- | --- |
| 1 | **后端 API 是否已存在**？PRD 提到 `GET /api/v1/cattle-global/data/{source}/{table}`，但未确认后端是否已实现 | **假设后端 API 已在开发中**。前端 API 层按 PRD 中约定的端点设计。如果后端尚未就绪，需要与后端对齐。 |
| 2 | **路由位置**：PRD 提到两个候选 — 爬虫控制台下 vs 行情分析下 | **选择行情分析模块**（`/market-analysis/cattle-global`），因为这是数据分析功能而非系统管理功能。在 CattleGlobalPanel 中增加"查看图表"入口链接。 |
| 3 | **大数据量表的聚合策略**：usa nass_cattle_data 423K 行，前端无法全量加载 | 设计聚合端点 `GET /api/v1/cattle-global/data/{source}/{table}/aggregated?granularity=month`，后端按月/周聚合后返回。前端在 rowCount > 5000 时自动切换为聚合模式。 |
| 4 | **关键表自动选择逻辑**：哪些表值得做图表？ | schema-analyzer 自动过滤：必须有 1 个时间列 + 至少 1 个数值列。对于纯文本表（如 comtrade 元数据表），标记为不可视化。 |
| 5 | **与现有 CattleGlobalPanel 的关系** | **并行增强** — CattleGlobalPanel 保持不变（爬虫管理），在卡片上新增"查看图表"按钮，点击跳转到新页面。不修改现有爬虫控制台核心逻辑。 |
| 6 | **多源对比看板中的"统一指标"** | 不做强制统一。每个源展示其代表性表的概览图，按源分组排列。用户自行对比。后续 P2 可做指标映射。 |

---

### A.6 Task Decomposition

#### A.6.1 Required Packages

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

#### A.6.2 Task List

##### T01: 数据适配层 + API 层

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

##### T02: 路由配置 + 入口页面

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

##### T03: 单源钻取详情页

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

##### T04: 多源对比看板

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

##### T05: 入口集成 + CattleGlobalPanel 联动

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

### A.7 Shared Knowledge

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

### A.8 Task Dependency Graph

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

### A.9 附录: 关键设计决策记录

#### A.9.1 为什么不做"统一指标映射"？

14 个源的表结构完全不同，强行抽象"屠宰量""出口量""价格指数"需要大量人工标注和映射表。当前阶段（P0）采用"各源独立展示"策略，用户在对比看板中查看各源的代表性概览图即可。P2 可引入指标映射配置。

#### A.9.2 为什么后端聚合端点而非前端采样？

usa nass_cattle_data 423K 行 ≈ 10MB JSON，网络传输 + 前端解析 + ECharts 渲染均会严重卡顿。后端按月聚合可压缩到 ~500 个数据点，体积缩小 1000 倍。前端仅在 rowCount ≤ 5000 时全量加载。

#### A.9.3 为什么新增 API_PREFIX 而非复用现有？

Cattle Global 数据有独立的 API 前缀 `/api/v1/cattle-global`，与现有的 `/api/v1/crawler` 和 `/api/v1/macro-analysis` 职责不同。需要新增 `API_PREFIX.CATTLE_GLOBAL = '/api/v1/cattle-global'`。

---

## Part B: 阿根廷数据源修复与增强

> 原文档：`docs/system_design.md` | 日期：2026-07-25 | 版本：v1.0

### B.1 实现方案

整体分为三个层次修改：

**P0 BugFix（后端注释+幽灵记录清理）**：
- 修正 `argentina_magyp.py` 的 `DATA_SOURCES` 字典注释，将前4个表标记为活跃、后2个标记为停更
- 在 `argentina_collector.py` 的 `_TABLES` 中移除停更表（`mercosur_price`/`international_price`）
- 通过 SQL 清理 `fetch_state` 表中 `source='argentina_datos'` 的7条幽灵记录

**P1 Liniers 交易量接入（后端新适配器+前端组件）**：
- 在 `argentina_ipcva.py` 新增 `ipcva_precios_liniers` 数据源，复用现有 IPCVA 适配器架构（aiohttp + BeautifulSoup），解析 HTML 表格获取 6 品类月度数据
- 在 `argentina_collector.py` 的 `_TABLES` 注册新表
- 前端在阿根廷 Dashboard 新增 Liniers 可视化组件（挂载到 S2 养殖段）
- 前后端通过已有 RESTful API（`/data/{source}/{table}`）自动透传，无需新增 API 端点

**P2 集成**：爬虫控制台 `argentina` 源已覆盖 IPCVA+MAGyP 采集；Liniers 作为 IPCVA 子源自动纳入，一键启动即可。

### B.2 框架选型

完全复用现有技术栈，无新增依赖：

| 层次 | 技术 | 说明 |
|------|------|------|
| 后端爬虫 | `aiohttp` + `BeautifulSoup` | 复用 IPCVA 适配器模式 |
| 数据库 | SQLite3（`cattle_argentina.db`） | 已有动态建表机制 |
| 后端API | FastAPI（`/api/v1/cattle-global`） | 已有 RESTful 端点 |
| 前端框架 | Vue 3 + TypeScript | 复用 `ArgentinaDashboard` 架构 |
| 图表 | ECharts（`echarts-builder`） | 复用 `buildMultiLineChart` |
| 数据加载 | `argentina-data.ts`（fetcher层） | 复用 `loadArgentinaDataViaAggregator` |
| 链段配置 | `chain-sections.ts` | 复用 `ARGENTINA_CHAIN_SECTIONS` |

### B.3 文件列表

| 操作 | 相对路径 | 说明 |
|------|----------|------|
| ✏️ 修改 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py` | 修正 DATA_SOURCES 注释 |
| ✏️ 修改 | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/argentina_collector.py` | 移除停更表、注册 ipcva_precios_liniers |
| ✏️ 修改 | `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_ipcva.py` | 新增 ipcva_precios_liniers 数据源 |
| 🆕 新建 | `src/views/market-analysis/cattle-global/components/argentina/ArgentinaLiniersSection.vue` | Liniers 交易量可视化组件 |
| ✏️ 修改 | `src/views/market-analysis/cattle-global/components/dashboard/chain-sections.ts` | 注册 Liniers 到 S2 养殖段 |
| ✏️ 修改 | `src/utils/cattle-global/argentina-data.ts` | 新增 liniersData 字段和数据加载 |
| ✏️ 修改 | `src/utils/cattle-global/argentina-labels.ts` | 新增 LINIERS_LABELS 翻译字典 |

### B.4 数据结构

#### B.4.1 数据库表结构 `ipcva_precios_liniers`

```sql
-- 动态建表（由 _ensure_table_dynamic 自动生成），预期结构：
CREATE TABLE IF NOT EXISTS "ipcva_precios_liniers" (
    "period" TEXT,           -- 日期 "YYYY-MM"（如 "2001-01"）
    "Novillos" REAL,         -- 阉公牛 (ARS/kg)
    "Novillitos" REAL,       -- 小阉公牛 (ARS/kg)
    "Toros" REAL,            -- 公牛 (ARS/kg)
    "Vacas" REAL,            -- 母牛 (ARS/kg)
    "Vaquillonas" REAL,      -- 青年母牛 (ARS/kg)
    "Terneros" REAL,         -- 犊牛 (ARS/kg)
    "row_hash" TEXT PRIMARY KEY
);
```

#### B.4.2 前端 TypeScript 接口

```typescript
// 新增到 ArgentinaDashboardData（argentina-data.ts）
export interface ArgentinaDashboardData {
  // ... 现有字段 ...
  /** Liniers 市场交易量（6品类月度数据） */
  liniersData: Record<string, number[]>
}
```

#### B.4.3 前端组件 Props

```typescript
// ArgentinaLiniersSection.vue
defineProps<{
  data: ArgentinaDashboardData
  open: boolean
}>()

defineEmits<{
  'update:open': [v: boolean]
}>()
```

### B.5 程序调用流程

```mermaid
sequenceDiagram
    participant User as 用户/爬虫控制台
    participant Collector as ArgentinaCollector
    participant IPCVA as argentina_ipcva.py
    participant HTTP as ipcva.agrositio.com
    participant DB as cattle_argentina.db
    participant API as FastAPI /data/{source}/{table}
    participant Fetcher as argentina-data.ts
    participant UI as ArgentinaLiniersSection.vue

    User->>Collector: 触发采集（一键启动/单独采集）
    Collector->>IPCVA: fetch_argentina_ipcva(source_db_path)
    IPCVA->>IPCVA: 遍历 IPCVA_PAGES（含 ipcva_precios_liniers）
    IPCVA->>HTTP: GET /estadisticas/vista_precios_liniers.php
    HTTP-->>IPCVA: HTML 页面（含 table 数据）
    IPCVA->>IPCVA: BeautifulSoup 解析 HTML → rows[]
    IPCVA->>DB: _ensure_table_dynamic(conn, table, rows[0])
    IPCVA->>DB: _insert_rows(conn, table, rows) → 写入+去重
    IPCVA->>DB: UPDATE fetch_state SET completed=1
    IPCVA-->>Collector: {inserted: N, skipped: 0, errors: 0}

    Note over User,UI: 前端加载流程

    User->>Fetcher: 打开阿根廷 Tab
    Fetcher->>API: GET /data/argentina/ipcva_precios_liniers
    API-->>Fetcher: {columns, rows, total}
    Fetcher->>Fetcher: rowsToRecord(rows, 'period') → liniersData
    Fetcher-->>UI: ArgentinaDashboardData.liniersData
    UI->>UI: buildMultiLineChart(liniersSeries) → ECharts option
    UI->>User: 6 品类折线图渲染
```

### B.6 待明确事项

| # | 事项 | 假设/处理 |
|---|------|-----------|
| 1 | `argentina_datos` 幽灵记录清理方式 | 通过 SQL 脚本直接在 `cattle_argentina.db` 中 `DELETE FROM fetch_state WHERE source='argentina_datos'`，在 argentina_collector.py 的 `_fetch_external` 开头执行 |
| 2 | Liniers HTML 表格的具体列名 | 假设表格列名为西班牙语品类名（Novillos/Novillitos/Toros/Vacas/Vaquillonas/Terneros），首列为月份标识。如实际 HTML 结构与假设不符，`_parse_html_tables` 的动态解析可自动适应 |
| 3 | 前端 Liniers 组件在链段中的位置 | 挂载到 S2 养殖段（`ArgentinaLiveCattleSection`），作为第8张图展示 |

### B.7 依赖包列表

无新增依赖。完全复用现有 `aiohttp`、`beautifulsoup4`、`echarts`、Vue 3 技术栈。

### B.8 任务列表

| Task ID | 任务名称 | 源文件 | 依赖 | 优先级 |
|---------|----------|--------|------|--------|
| T01 | P0 BugFix：修正 MAGyP 注释 + 清理幽灵记录 + 修正 _TABLES | `argentina_magyp.py`, `argentina_collector.py` | 无 | P0 |
| T02 | P1 后端：新增 ipcva_precios_liniers 适配器 + 注册到 Collector | `argentina_ipcva.py`, `argentina_collector.py` | T01 | P1 |
| T03 | P1 前端：数据加载层更新（argentina-data.ts + labels + fetcher） | `argentina-data.ts`, `argentina-labels.ts` | T02 | P1 |
| T04 | P1 前端：Liniers 可视化组件 + 链段注册 | `ArgentinaLiniersSection.vue`(新), `chain-sections.ts` | T03 | P1 |
| T05 | P2 端到端集成验证 + 数据初始入库 | 无代码变更（验证+执行） | T01,T02,T03,T04 | P2 |

### B.9 共享知识

```
- 所有表使用动态建表机制（_ensure_table_dynamic），无需手动 CREATE TABLE
- row_hash 使用 MD5(sorted items) 去重
- fetch_state 表主键 (source, dataset, slice_key)，IPCVA source="argentina_ipcva"
- 前端数据加载统一走 fetchCountryTables('argentina') + rowsToRecord()
- 链段配置在 chain-sections.ts 的 ARGENTINA_CHAIN_SECTIONS 数组中
- ECharts 图表统一使用 echarts-builder.ts 的 buildMultiLineChart()
- 颜色令牌：--art-success(#22c55e)涨 / --art-error(#ef4444)跌
- 所有日期使用 YYYY-MM 或 YYYY-MM-DD 格式
- IPCVA 页面基础 URL：https://ipcva.agrositio.com
- 西班牙语月份翻译字典在 argentina_magyp.py 的 _translate_time_value()
```

### B.10 任务依赖图

```mermaid
graph TD
    T01["T01: P0 BugFix<br/>MAGyP注释 + 幽灵记录 + _TABLES"] --> T02["T02: P1 后端<br/>Liniers适配器 + Collector注册"]
    T02 --> T03["T03: P1 前端数据层<br/>argentina-data + labels"]
    T03 --> T04["T04: P1 前端组件<br/>Liniers可视化 + 链段"]
    T01 --> T05["T05: P2 集成验证<br/>端到端 + 数据入库"]
    T02 --> T05
    T03 --> T05
    T04 --> T05
```

---

## Part C: 巴西 Dashboard 上游-国际板块

> 原文档：`deliverables/legacy/system_design.md` | 日期：2025-07-08

### C.1 实现方案

#### C.1.1 核心技术挑战

| 挑战 | 分析 |
|------|------|
| **OWID 数据源退役** | `DEPRECATED_SOURCES` 已标记 `owid`，`CROSS_SOURCE_FILTERS` 中 7 国各 2 条 owid 配置需删除（14条），`COUNTRY_META_MAP` 中 `inventory`/`production` 的 source 需从 OWID 改为 FAO |
| **FAO 价格数据提取** | 从跨国源 `cattle_fao__fao_prices` 中按 `element` 字段区分 USD 价格和 PPI 指数，按 `item` 字段筛选牛肉相关商品 |
| **COMTRADE 贸易数据提取** | 从跨国源 `cattle_comtrade__comtrade_trade` 中按 `flow` 字段（X=出口, M=进口）和 HS 编码数组过滤 |
| **复用现有 Builder** | `buildMultiLineChart`、`buildStackedLineChart`、`buildAreaChart` 已存在，无需新建 |
| **BrazilAggregatedData 类型扩展** | 新增 5 个字段，兼容现有中下游图表不变 |

#### C.1.2 框架和库选型

| 类别 | 选型 | 理由 |
|------|------|------|
| 前端框架 | Vue 3 + Composition API | 项目现有技术栈，不改变 |
| 类型系统 | TypeScript | 项目现有 |
| 图表库 | ECharts 5（通过 echarts-builder 封装） | 项目现有，`buildMultiLineChart`/`buildStackedLineChart`/`buildAreaChart` 已可用 |
| UI 组件 | Element Plus + ChartTableCard | 项目现有 |
| 数据聚合 | 纯函数（country-aggregator.ts） | 项目现有模式 |
| 数据库 | SQLite（cattle_fao.db / cattle_comtrade.db） | 项目现有，通过后端 API 访问 |
| 外部依赖 | **无新增** | 本次改动不引入任何新包 |

#### C.1.3 架构模式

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

### C.2 文件列表

| 文件路径 | 操作 | 说明 |
|----------|------|------|
| `src/types/cattle-global.ts` | **修改** | `BrazilAggregatedData` 新增 5 个字段 |
| `src/utils/cattle-global/country-aggregator.ts` | **修改** | (1) 删除 `CROSS_SOURCE_FILTERS` 中 7 国 owid 配置 (2) 修改 `COUNTRY_META_MAP` 中 OWID→FAO (3) `aggregateBrazilData()` 新增跨源加载 + 5 个 extract 函数 |
| `src/views/market-analysis/cattle-global/components/BrazilDashboard.vue` | **修改** | 新增"上游-国际"ChainSection + 5 张 ChartTableCard + computed 选项 |
| `src/api/market/cattle-global.ts` | **修改** | `DEPRECATED_SOURCES` 确认已含 `owid`（无需改动，仅确认） |

---

### C.3 数据结构与接口

#### C.3.1 DB 查询结果（关键数据）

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

#### C.3.2 BrazilAggregatedData 类型扩展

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

#### C.3.3 新增提取函数签名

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

---

### C.4 程序调用流程

#### C.4.1 完整数据加载与渲染时序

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

---

### C.5 待明确事项

| # | 问题 | 当前假设 |
|---|------|----------|
| 1 | **FAO USD 价格图商品数**：PRD 说"4 商品"，但 DB 中仅 3 个 item 有 USD 数据。 | A1 图用 3 条线，A2 图用 5 条线。如产品确认需要恰好 4 条，需补充数据采集。 |
| 2 | **FAO item 中文名映射**：DB 中的 item 是英文名，图表 legend 是否需要用中文？ | 使用英文原名作为 series name（与项目现有模式一致）。 |
| 3 | **COMTRADE HS code 名称**：图表 legend 显示 HS 编码还是 HS 名称？ | 使用 HS 编码作为 series name（DB 中 `hs_name` 存在编码问题）。 |
| 4 | **aggregateBrazilData 跨源加载**：是否复用 `fetchCrossSourceData` 模式？ | 复用 `fetchCrossSourceData` 模式，按 `area='Brazil'` / `reporter_code=76` 过滤。 |
| 5 | **COMTRADE 过滤方式**：DB 中 `reporter_name` 存在编码问题。 | 使用 `reporter_code=76`（巴西 UN 代码）过滤。 |

---

### C.6 依赖包列表

本次改动不新增任何第三方依赖，完全复用现有技术栈：

```
- vue@^3.x: 前端框架（现有）
- echarts@^5.x: 图表库（现有）
- element-plus@^2.x: UI 组件库（现有）
- typescript@^5.x: 类型系统（现有）
```

### C.7 任务列表

| Task ID | 任务名称 | 源文件 | 依赖 | 优先级 |
|---------|----------|--------|------|--------|
| **T01** | **OWID 引用清除 + 类型扩展** | `src/types/cattle-global.ts`（修改）、`src/utils/cattle-global/country-aggregator.ts`（修改）、`src/api/market/cattle-global.ts`（确认） | 无 | P0 |
| **T02** | **FAO + COMTRADE 数据提取函数** | `src/utils/cattle-global/country-aggregator.ts`（修改） | T01 | P0 |
| **T03** | **BrazilDashboard 上游-国际板块 UI** | `src/views/market-analysis/cattle-global/components/BrazilDashboard.vue`（修改） | T02 | P0 |

#### T01 详细说明：OWID 引用清除 + 类型扩展

**包含的子任务：**

1. **`country-aggregator.ts` — 删除 `CROSS_SOURCE_FILTERS` 中 7 国的 owid 配置**（14 条）
2. **`country-aggregator.ts` — 修改 `COUNTRY_META_MAP`**：7 国的 `inventory.source` 和 `production.source` 从 `'OWID'` 改为 `'FAO'`
3. **`src/api/market/cattle-global.ts` — 确认 `DEPRECATED_SOURCES` 已含 `'owid'`**
4. **`src/types/cattle-global.ts` — `BrazilAggregatedData` 新增 5 个字段**

#### T02 详细说明：FAO + COMTRADE 数据提取函数

**包含的子任务：**

1. **新增常量定义**：`BEEF_HS_CODES`、`FAO_BEEF_ITEMS_USD`、`FAO_BEEF_ITEMS_PPI`
2. **改造 `aggregateBrazilData()`**：新增跨国源加载（FAO + COMTRADE）
3. **新增 5 个 extract 函数**：`extractFaoProducerPriceUsd()`, `extractFaoProducerPriceIndex()`, `extractComtradeBeefExport()`, `extractComtradeBeefImport()`, `extractComtradeBeefNetExport()`

#### T03 详细说明：BrazilDashboard 上游-国际板块 UI

**包含的子任务：**

1. 新增 `upstream` chainOpen 状态（默认展开）
2. 新增 5 个 computed 属性（chartA1Option ~ chartA5Option）
3. 更新 `hasAnyChart` 和 `upstreamChartCount` computed
4. 在模板中新增 "上游-国际" ChainSection

### C.8 共享知识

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

### 跨国源表 key 命名规范
// FAO:  'cattle_fao__fao_prices'
// COMTRADE: 'cattle_comtrade__comtrade_trade'
```

### C.9 任务依赖图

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

## 附录: 跨子系统共享约定

以下约定在 Part A、B、C 中通用：

```
## 通用技术栈
- 前端: Vue 3 + TypeScript + ECharts 5 + Element Plus + Tailwind CSS
- 后端: FastAPI + aiohttp + BeautifulSoup + SQLite3
- 图表: echarts-builder.ts (buildMultiLineChart / buildStackedLineChart / buildAreaChart)
- HTTP: authFetch + createRawApi (api-base.ts)

## 通用命名规范
- 数据库表: snake_case
- TypeScript 类型: PascalCase
- Vue 组件: PascalCase
- 函数: camelCase
- 常量: UPPER_SNAKE_CASE

## 通用设计原则
- 不新增第三方依赖，全部复用现有技术栈
- 不修改现有组件的核心逻辑
- 适配层使用纯函数，无副作用
- 数据流单向: API → 适配层 → ECharts option → 组件渲染
```
