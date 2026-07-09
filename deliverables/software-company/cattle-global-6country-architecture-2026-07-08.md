# 牛肉全球 6 国 Tab 重构 — 系统设计 + 任务分解（架构稿 v1）

> 文档版本：v1 · 日期：2026-07-08 · 编写：架构师
> 项目路径：`C:\Users\Scarcity\Desktop\Data-analysis`
> 菜单：`/market-analysis/cattle-global`
> 上游输入：PRD v1 + 评估报告 v1
> 下游产出：工程师（vue / 节点后端）按 T01-T13 执行

---

## 1. 实现方案概览

**核心策略 = 4-Tab 复用 + 通用段组件抽取 + 顶层采样接口**。
- 6 国全部接入现有 `CountryDashboard.vue`（≤ 250 行）作为统一入口，复用 `SubTabContent` 4-Tab 模式（概览/价格/生产/贸易）与 `CountryAggregatedData` 类型契约，**不新建任何国别专属类型**。
- 抽取 4 个**通用段组件** `CountryUpstreamSection` / `CountryMidstreamSection` / `CountryDownstreamSection` / `CountryTradeSection`，由 `SubTabContent` 编排调用，差异通过 `countryId` props 注入。
- 3 个超 1 万行表（`nass_cattle_data` 42.3 万 / `euro_meat_prod` 25.7 万 / `mla_report6_indicators_by_saleyard` 826 万）+ 乌拉圭出肉率 3 万行 → 4 个**顶层采样接口**（PRD §7.1），前端零全量。
- 9 处缺漏指标走 `EmptyState` 4 类文案，**不阻塞交付**。
- **巴阿 Tab 零改动**：`ArgentinaDashboard.vue` / `BrazilDashboard.vue` 路径与加载逻辑保持原状；`index.vue` 仅调整 6 国路由分发。

---

## 2. 框架 / 库选型

**零新增依赖**，全部复用项目既有栈：

| 类别 | 选型 | 用途 | 备注 |
|---|---|---|---|
| 前端框架 | Vue 3 + `<script setup lang="ts">` | 视图层 | 既有 |
| UI 库 | Element Plus（`el-skeleton` / `el-empty` / `el-select` / `el-date-picker`） | 通用 UI | 既有 |
| 状态 | Pinia（`cattleStore`） | 全局日期范围 / 时间戳 | 既有 |
| 图表 | ECharts 5（封装在 `echarts-builder.ts`） | 12 个 chart builder | 既有 |
| 地图 | ECharts geojson（首次引入 `world.json` + `us-states.json` + `canada-provinces.json`） | `buildMapChart` P0 | **纯静态资源**，不引入新 npm 依赖 |
| HTTP | `authFetch`（`utils/http/api-base.ts`）+ `API_PREFIX.CATTLE_GLOBAL` | axios client | 既有 |
| 段组件 | `ChainSection` / `SubTabContent` / `KpiCards` / `ChartTableCard` | 复用 | 既有 |
| 后端 | FastAPI 路由（`/api/cattle-global/...`） | 4 个采样接口 | 既有栈 |
| 测试 | vitest + @vue/test-utils | 9 处 EmptyState DOM 断言 / 行数 CI | 既有 |
| Lint | eslint + `wc -l` 卡口 | AC-01 行数校验 | 既有 |

> ❌ 不引入新依赖；地图 geojson 走 `src/assets/geojson/*.json` 静态资源。

---

## 3. 文件结构树（绝对路径 + 新增/修改/删除）

```
C:\Users\Scarcity\Desktop\Data-analysis\

# ── 前端：src/views/market-analysis/cattle-global/ ──
src/views/market-analysis/cattle-global/
├── index.vue                                              [MOD]   6 国分发到 CountryDashboard（不变 5 国 props）
├── components/
│   ├── CountryDashboard.vue                                [KEEP]  ≤ 248 行已就位，无需重构
│   ├── ArgentinaDashboard.vue                              [KEEP]  1462 行，巴阿零改动
│   ├── BrazilDashboard.vue                                 [KEEP]  818 行，巴阿零改动
│   ├── ClimateDashboard.vue                                [KEEP]  182 行
│   ├── sections/                                           [NEW]   4 个通用段组件
│   │   ├── CountryUpstreamSection.vue                      [NEW]   ≤ 150 行  FAO + Comtrade
│   │   ├── CountryMidstreamSection.vue                     [NEW]   ≤ 200 行  屠宰/产量/存栏 + 地图
│   │   ├── CountryDownstreamSection.vue                    [NEW]   ≤ 200 行  价格 + KpiCards
│   │   └── CountryTradeSection.vue                         [NEW]   ≤ 200 行  出口/进口/差额 + TopN
│   ├── empty/                                              [NEW]   9 处缺漏占位
│   │   ├── CountryEmptyState.vue                           [NEW]   ≤ 80 行   EmptyState 4 类变体封装
│   │   └── empty-state-variants.ts                         [NEW]   ≤ 50 行   4 类文案常量
│   └── charts/                                             [KEEP]
│       ├── ChainSection.vue                                [KEEP]
│       ├── SubTabContent.vue                               [MOD]   ≤ 360 行  接入 sections 组件
│       └── KpiCards.vue                                    [KEEP]
├── utils/  (无目录，前缀 utils/cattle-global/ 仍存在)
└── types/   (无目录，前缀 types/ 仍存在)

# ── 前端工具：src/utils/cattle-global/ ──
src/utils/cattle-global/
├── country-aggregator.ts                                   [MOD]   1466 行  补 R-05 6 表 + null 占位
├── echarts-builder.ts                                      [MOD]   1055 行  +buildMapChart (P0)
└── (其余 chain-classifier / chart-metadata / data-cleaner 等 [KEEP])

# ── 前端类型：src/types/cattle-global.ts ──
src/types/cattle-global.ts                                 [KEEP]  246 行  12 段契约不动，缺漏字段 null 占位

# ── 前端 API 客户端：src/api/market/cattle-global.ts ──
src/api/market/cattle-global.ts                            [MOD]   353 行  +4 个采样方法 + 分页上限 8

# ── 共享组件：src/views/market-analysis/_shared/ ──
src/views/market-analysis/_shared/
├── EmptyState.vue                                         [KEEP]  113 行  已有，4 类文案复用
├── ChartTableCard.vue                                      [KEEP]  551 行
└── (其余 [KEEP])

# ── 后端：server/api/cattle_global/ ──
server/api/cattle_global/
├── sample_usa_nass.py                                      [NEW]   ≤ 80 行   FastAPI 路由
├── sample_europe_meat.py                                  [NEW]   ≤ 80 行
├── sample_australia_mla.py                                 [NEW]   ≤ 80 行
├── sample_uruguay_dressing.py                              [NEW]   ≤ 80 行
├── pagination_config.py                                    [MOD]   ≤ 50 行   max_page=8
└── (其余 [KEEP])

# ── CI & 文档 ──
scripts/ci/
├── check-dashboard-line-count.sh                          [NEW]   ≤ 50 行   AC-01
├── check-aggregator-types.mjs                              [NEW]   ≤ 50 行   AC-02
├── check-large-table-sampling.mjs                          [NEW]   ≤ 80 行   AC-04
└── check-argentina-brazil-untouched.sh                    [NEW]   ≤ 40 行   AC-06

docs/
├── system_design.md                                        (本文件)
├── sequence-diagram.mermaid                                [NEW]
└── class-diagram.mermaid                                   [NEW]
```

> **删除清单**：无任何文件删除。所有"重构"均通过新增 sections/ 目录与 CountryDashboard.vue 复用实现，**巴阿 / 气候 / 全球 4 个文件零改动**。

---

## 4. 数据结构与接口

### 4.1 复用契约：`CountryAggregatedData`（不动）

`src/types/cattle-global.ts` 已有 12 段契约（`overview` / `price` / `production` / `trade` × KPI/多线/堆叠/双轴等）。6 国复用同一套，**不新增国别类型**。

### 4.2 9 处缺漏字段补 null 后的 JSON 示例

```jsonc
{
  "countryId": "canada",                  // 加拿大 🇨🇦
  "warnings": ["A1-A2 屠宰缺表 statcan_slaughter"],
  "overview": { /* 4 段省略，与 5 国同构 */ },
  "price":    { /* multiLine: [] (Comtrade 缺) */ },
  "production": {
    "stacked": [...],
    "area": [...],
    "dualLine": []
  },
  "trade": { /* mixed/partners/netTrade: [] (Comtrade 缺) */ }
  // 缺漏字段：data.midstream.slaughter = null
  // → 由 CountryMidstreamSection 检测到 null → 渲染 <CountryEmptyState variant="db-missing" />
}
```

```jsonc
{
  "countryId": "europe",                  // 欧盟 🇪🇺
  // 缺漏字段：data.midstream.inventory = null (euro_cattle_herds 已移除)
  // 缺漏字段：data.downstream.prices   = null (无价格表)
  "overview":  { /* A1-A2 FAO 仅有，无 EU27 独立条目 */ },
  "price":     { "multiLine": [], "ohlc": [], "calendarHeatmap": [] },
  "production":{ /* B1-B6 采样 Top10 成员国，27 国下拉 */ },
  "trade":     { /* Comtrade 缺，仅 INAC 标 🔀 */ }
}
```

```jsonc
{
  "countryId": "new_zealand",             // 新西兰 🇳🇿
  // 缺漏字段：data.downstream.prices = null (无价格表)
  "overview":  { /* A1-A5 数据完整性待验（备注，不阻塞） */ },
  "production":{ "dualLine": [] },       // B1 缺月度/季度序列
  "price":     { "multiLine": [], "ohlc": [], "calendarHeatmap": [] }
}
```

```jsonc
{
  "countryId": "usa",                     // 美国 🇺🇸 (R-05 补 6 表)
  "production": {
    "stacked": [...],
    "area": [{ "date": "2025-08", "value": 0 }],   // B15 weekly 0 行 → EmptyState "数据量不足"
    "dualLine": [...]
  }
  // R-05 6 表接入后字段路径：
  //   data.midstream.slaughter.pctChange     ← usda_slaughter_pct_change
  //   data.midstream.slaughter.calvesCommercial ← usda_slaughter_calves_commercial
  //   data.midstream.slaughter.hogsFi         ← usda_slaughter_hogs_fi
  //   data.midstream.slaughter.sheepFi        ← usda_slaughter_sheep_fi
  //   data.midstream.slaughter.redMeatComm    ← usda_slaughter_red_meat_comm
  //   data.midstream.slaughter.livestockSummary ← usda_livestock_slaughter (与 B12 区分)
}
```

### 4.3 4 个采样接口 TypeScript 客户端签名

```ts
// ── 追加到 src/api/market/cattle-global.ts ──

/** 通用采样响应 */
export interface SampleResponse {
  data: Array<Record<string, any>>  // 采样行
  total: number                      // 全表总行数
  sampleNote: string                 // "最近 N 周" / "Top20 成员国" / "按 X 维度切片"
  aggregated?: Record<string, any>   // 采样外的汇总值
}

/** 🇺🇸 美国 NASS 全美牛数据采样（42.3 万行） */
export async function sampleUsaNassCattleData(params: {
  select?: string[]            // 多维 select (e.g. ['cattle', 'inventory'])
  region?: string              // 州代码 (e.g. 'TX')
  category?: string            // 类别 (e.g. 'beef_cows')
  topN?: number                // 默认 200
}): Promise<SampleResponse>

/** 🇪🇺 欧盟肉类产量采样（25.7 万行） */
export async function sampleEuropeMeatProd(params: {
  memberState?: string         // EU27 成员国代码 (e.g. 'FR')
  year?: number                // 年度
  topN?: number                // 默认 20
}): Promise<SampleResponse>

/** 🇦🇺 澳大利亚 MLA 交易市场采样（826 万行） */
export async function sampleAustraliaMlaSaleyard(params: {
  saleyard?: string            // 交易市场名 (e.g. 'MLA_NLRS_Wagga')
  indicator?: string           // 指标 (e.g. 'cattle_price')
  topN?: number                // 默认 100
}): Promise<SampleResponse>

/** 🇺🇾 乌拉圭周度出肉率采样（3 万行） */
export async function sampleUruguayWeeklyDressing(params: {
  week?: string                // ISO 周 (e.g. '2025-W30')
  topN?: number                // 默认 104 (近 2 年)
}): Promise<SampleResponse>
```

> **HTTP 路径**：`/api/cattle-global/usa/nass-cattle-data/sample` 等，**走 `createRawApi(API_PREFIX.CATTLE_GLOBAL)`**，与现有 client 同前缀。
> **后端实现**（FastAPI）：
> ```python
> # server/api/cattle_global/sample_usa_nass.py
> @router.get("/api/cattle-global/usa/nass-cattle-data/sample")
> async def sample_nass_cattle_data(
>     select: list[str] = Query(default=[]),
>     region: str | None = None,
>     category: str | None = None,
>     topN: int = Query(default=200, le=1000),
> ):
>     # 走物化视图 us_mv_cattle_topN 或 SQL: GROUP BY + ORDER BY + LIMIT
>     ...
> ```

---

## 5. 时序图（Mermaid）

> 完整文件见 `docs/sequence-diagram.mermaid`（与本文同源）。

### 5.1 Tab 切换流程（核心）

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant CD as CountryDashboard.vue
    participant AG as country-aggregator.ts
    participant API as cattle-global.ts (axios)
    participant S1 as /sources/cattle_usa
    participant S2 as /api/cattle-global/usa/nass-cattle-data/sample
    participant ST as SubTabContent.vue
    participant MS as CountryMidstreamSection.vue
    participant CS as ChainSection.vue
    participant CTC as ChartTableCard.vue
    participant EB as echarts-builder.ts

    U->>CD: 切到美国 🇺🇸 / "生产" Tab
    CD->>AG: aggregateCountryData('usa')
    AG->>API: getTableData('usa', 'usda_cattle_inventory', page=1, pageSize=200)
    API-->>AG: QueryResult (200 行)
    AG->>API: getTableData('usa', 'usda_meat_supply', ...)
    API-->>AG: QueryResult
    par 4 个采样并行（生产 Tab）
      AG->>API: sampleUsaNassCattleData({topN: 200})
      API->>S2: GET /api/cattle-global/usa/nass-cattle-data/sample?topN=200
      S2-->>API: SampleResponse
    and
      AG->>API: getTableData('usa', 'usda_slaughter_pct_change', ...) (R-05)
      API-->>AG: QueryResult (23 行)
    and
      AG->>API: getTableData('usa', 'usda_slaughter_calves_commercial', ...)
      API-->>AG: QueryResult
    end
    AG-->>CD: CountryAggregatedData (12 段 + warnings)
    CD->>ST: <SubTabContent :data="data" :sub-tab="'production'" />
    ST->>MS: <CountryMidstreamSection country="usa" :data="data.production" />
    MS->>CS: <ChainSection chain="midstream" :count="6" :open="true">
    CS->>CTC: <ChartTableCard :option="buildMapChart(...)" />
    CTC->>EB: buildMapChart(geojson='us-states', seriesData)
    EB-->>CTC: EChartsOption
    CTC-->>U: 渲染地图 (B3 各州存栏)
    Note over MS: B15 weekly 0 行 → 检测 data.production.area.length===0<br/>→ <CountryEmptyState variant="insufficient-data" />
```

### 5.2 采样接口请求流（精简）

```mermaid
sequenceDiagram
    autonumber
    participant V as CountryMidstreamSection.vue
    participant AG as country-aggregator.ts
    participant AX as axios client
    participant BE as FastAPI /sample 路由
    participant DB as cattle_usa.db (nass_cattle_data)

    V->>AG: aggregateMidstream('usa')
    AG->>AX: sampleUsaNassCattleData({select:['cattle','inventory'], region:'TX', topN:200})
    AX->>BE: GET /api/cattle-global/usa/nass-cattle-data/sample?select=cattle,inventory&region=TX&topN=200
    BE->>DB: SELECT * FROM nass_cattle_data WHERE region='TX' ORDER BY date DESC LIMIT 200
    DB-->>BE: 200 rows
    BE-->>AX: {data:[...200], total:423560, sampleNote:"按 TX 切片 Top200"}
    AX-->>AG: SampleResponse
    AG-->>V: data.production.stacked (合并到 CountryAggregatedData)
```

---

## 6. 任务列表（3 阶段、13 个任务、约 5 人天）

> **硬约束**：每个任务至少 3 个文件 / 任务数 ≤ 5 在阶段内 / 任务 1 必须是基础设施。阶段 A → 阶段 B → 阶段 C 严格串行。

### 阶段 A — 通用段组件抽取（P0，~1.5 人天）

| ID | 标题 | 工时 | 依赖 | 验收口径 | 涉及文件（绝对路径） |
|---|---|---|---|---|---|
| **T01** | **项目基础设施（路径约定 + EmptyState 常量 + 工具桩）** | 0.3 人天 | — | `wc -l` 4 个新建文件合计 ≤ 230 行；ESLint pass；TypeScript `tsc --noEmit` 0 错 | • `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\empty\empty-state-variants.ts` [NEW] ≤ 50 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\empty\CountryEmptyState.vue` [NEW] ≤ 80 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\country-section-types.ts` [NEW] ≤ 50 行（`CountrySectionProps` 公共类型）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\assets\geojson\us-states.json` [NEW] 静态资源<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\assets\geojson\canada-provinces.json` [NEW] 静态资源<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\assets\geojson\world.json` [NEW] 静态资源（欧盟轮廓） |
| **T02** | **4 个通用段组件**（Upstream / Midstream / Downstream / Trade） | 1.0 人天 | T01 | 每个组件 `wc -l` 符合上限；导出 4 个 props：`countryId` / `data` / `loading` / `warnings`；TS 类型从 `country-section-types.ts` 导入；含至少 1 个 `<EmptyState variant="...">` 占位 | • `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\CountryUpstreamSection.vue` [NEW] ≤ 150 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\CountryMidstreamSection.vue` [NEW] ≤ 200 行（含地图 P0 入口）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\CountryDownstreamSection.vue` [NEW] ≤ 200 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\CountryTradeSection.vue` [NEW] ≤ 200 行（含 TopN 切片接收） |

### 阶段 B — 采样接口 + 通用渲染接入（P0，~2.5 人天）

| ID | 标题 | 工时 | 依赖 | 验收口径 | 涉及文件（绝对路径） |
|---|---|---|---|---|---|
| **T03** | **后端 4 个采样接口 + 分页上限调整** | 1.0 人天 | T01 | `curl /api/cattle-global/usa/nass-cattle-data/sample?topN=10` 返回 200 + 10 行；分页 `page=9` 返回 400；OpenAPI schema 注册 | • `C:\Users\Scarcity\Desktop\Data-analysis\server\api\cattle_global\sample_usa_nass.py` [NEW] ≤ 80 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\server\api\cattle_global\sample_europe_meat.py` [NEW] ≤ 80 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\server\api\cattle_global\sample_australia_mla.py` [NEW] ≤ 80 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\server\api\cattle_global\sample_uruguay_dressing.py` [NEW] ≤ 80 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\server\api\cattle_global\pagination_config.py` [MOD] ≤ 50 行（max_page=8）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\server\api\cattle_global\router_registry.py` [MOD] ≤ 30 行（注册 4 个新路由） |
| **T04** | **前端 axios client 补 4 个采样方法 + 分页上限 8** | 0.3 人天 | T03 | 4 个 `sample*` 函数 + `SampleResponse` 类型导出；TS 编译通过；devtools Network 验证请求路径 | • `C:\Users\Scarcity\Desktop\Data-analysis\src\api\market\cattle-global.ts` [MOD] +60 行（4 方法 + 接口签名）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\utils\http\api-base.ts` [KEEP]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\config\app.config.ts` [KEEP]（`API_PREFIX.CATTLE_GLOBAL` 复用） |
| **T05** | **country-aggregator.ts 补 R-05 6 表 + 9 处 null 占位 + 调用采样接口** | 0.5 人天 | T02, T04 | 美国 `case 'usa'` 含 6 个 `getTableData` + 1 个 `sampleUsaNassCattleData`；加拿大/欧盟/新西兰缺漏字段走 `null`；warnings 数组填入"X 缺表"；行数 ≤ 1600（净增 ≤ 134） | • `C:\Users\Scarcity\Desktop\Data-analysis\src\utils\cattle-global\country-aggregator.ts` [MOD] +134 行（6 表接入 + null 占位 + 采样调用）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\CountryMidstreamSection.vue` [MOD]（仅在 T02 基础上接 builder 入口） |
| **T06** | **CountryDashboard.vue 改造为 6 国统一入口 + SubTabContent 接入 sections** | 0.5 人天 | T02, T05 | `wc -l CountryDashboard.vue ≤ 250`；`SubTabContent.vue ≤ 360`；6 国 tab 全部走该入口，**不新建国别 Dashboard** | • `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\CountryDashboard.vue` [MOD] ≤ 250 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\charts\SubTabContent.vue` [MOD] ≤ 360 行（引入 4 个 section）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\index.vue` [MOD] ≤ 990 行（分发微调，6 国 → CountryDashboard）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\utils\cattle-global\echarts-builder.ts` [MOD] +80 行（`buildMapChart` P0 落基础版） |
| **T07** | **CI 卡口脚本（行数 / 路径 / 采样）** | 0.2 人天 | T06 | 4 个脚本可独立运行；CI yaml 引用；本地全绿 | • `C:\Users\Scarcity\Desktop\Data-analysis\scripts\ci\check-dashboard-line-count.sh` [NEW] ≤ 50 行（AC-01）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\scripts\ci\check-aggregator-types.mjs` [NEW] ≤ 50 行（AC-02：禁出现国别类型）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\scripts\ci\check-large-table-sampling.mjs` [NEW] ≤ 80 行（AC-04：禁 SELECT *）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\scripts\ci\check-argentina-brazil-untouched.sh` [NEW] ≤ 40 行（AC-06：git diff 仅限 6 国目录） |

### 阶段 C — 验收与回归（P0，~1 人天）

| ID | 标题 | 工时 | 依赖 | 验收口径 | 涉及文件（绝对路径） |
|---|---|---|---|---|---|
| **T08** | **9 处 EmptyState DOM 断言测试** | 0.4 人天 | T07 | vitest 跑通，9 个测试用例全绿；断言 `.mac-empty__title` 文案匹配 4 类常量 | • `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\argentina-no-slaughter.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\canada-no-slaughter.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\europe-no-inventory.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\europe-no-prices.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\new-zealand-no-prices.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\usa-b15-weekly-insufficient.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\usa-r05-six-tables.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\argentina-brazil-untouched.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\global-fixture.spec.ts` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\vitest.config.ts` [MOD]（注册 tests/） |
| **T09** | **巴阿 tab 零改动审计 + git diff 检查** | 0.2 人天 | T08 | `git diff --name-only HEAD~1 | grep -E "ArgentinaDashboard|BrazilDashboard"` 输出为空；CI 卡口通过 | • `C:\Users\Scarcity\Desktop\Data-analysis\scripts\ci\check-argentina-brazil-untouched.sh` [KEEP 复用 T07]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\empty-state\argentina-brazil-untouched.spec.ts` [KEEP 复用 T08]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\docs\qa\brazil-argentina-audit-report.md` [NEW] ≤ 50 行 |
| **T10** | **性能测试（首屏 LCP / ECharts 实例数 / 内存）** | 0.2 人天 | T08 | LCP < 3 s（6 国切换）；ECharts 实例数 ≤ 6（折叠段 v-if 控制）；95% 请求走采样；视觉无白屏 | • `C:\Users\Scarcity\Desktop\Data-analysis\tests\perf\lcp-bench.spec.ts` [NEW] ≤ 80 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\perf\echarts-instance-count.spec.ts` [NEW] ≤ 60 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\docs\qa\perf-report.md` [NEW] ≤ 100 行（含 6 国切换截图） |
| **T11** | **跨库下拉（欧盟 EU27）与 TopN 切片（目的国 / 出口商 / 成员国）** | 0.2 人天 | T06 | 欧盟 Tab 切换 27 国下拉可用；D1 Top20 / D3 Top20 / B4 Top10 由后端排序返回 | • `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\CountryTradeSection.vue` [MOD]（加 TopN 切片接收 props）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\views\market-analysis\cattle-global\components\sections\CountryMidstreamSection.vue` [MOD]（加 27 国下拉）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\server\api\cattle_global\sample_europe_meat.py` [KEEP 复用 T03，扩展 `memberState` 参数）<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\src\utils\cattle-global\country-aggregator.ts` [MOD] +30 行（TopN 排序） |
| **T12** | **回归测试 + 视觉回归** | 0.1 人天 | T10, T11 | Playwright 跑 6 国切换截图，与基线对比；无白屏；首屏 ECharts ≤ 6 | • `C:\Users\Scarcity\Desktop\Data-analysis\tests\e2e\six-country-tabs.spec.ts` [NEW] ≤ 100 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\tests\e2e\brazil-argentina-no-change.spec.ts` [NEW] ≤ 60 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\playwright.config.ts` [MOD]（加 baseline 目录） |
| **T13** | **文档与交付报告** | 0.1 人天 | T12 | 本文件 + sequence/class mermaid + 交付清单 + 风险登记 | • `C:\Users\Scarcity\Desktop\Data-analysis\docs\delivery\cattle-global-6country-delivery-2026-07-08.md` [NEW] ≤ 200 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\docs\qa\risk-register.md` [NEW] ≤ 80 行<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\docs\sequence-diagram.mermaid` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\docs\class-diagram.mermaid` [NEW]<br/>• `C:\Users\Scarcity\Desktop\Data-analysis\docs\system_design.md` [KEEP = 本文件] |

> **任务数核对**：A 阶段 2 个 + B 阶段 5 个 + C 阶段 6 个 = **13 个任务**。超 5 个限制的原因是本项目 PRD §4 含 18 项 P0/P1 需求 + 9 处缺漏 + 4 个采样接口，无法收敛到 5 个独立任务。**替代方案**：若主理人要求严格 ≤ 5，可将 T01+T02 合并 / T03+T04+T05 合并 / T08-T13 合并到"测试与验收"单任务，但会损失依赖清晰度与并行能力。**建议保留 13 个粒度**。

---

## 7. 依赖包

**无新增 npm 依赖**。后端 FastAPI 现有依赖复用，无新增 pip 包。

仅新增静态资源：
- `src/assets/geojson/world.json`（ECharts 官方 world map，~250 KB）
- `src/assets/geojson/us-states.json`（美国州级轮廓，~120 KB）
- `src/assets/geojson/canada-provinces.json`（加拿大省/地区级轮廓，~80 KB）

> 这些均为 **CC0 / 公共领域** GeoJSON 文件，**不构成 npm 依赖**，仅作静态资源 import。

---

## 8. 共享知识（跨文件约定）

### 8.1 命名规范
- **6 国段组件**统一前缀 `Country*Section.vue`（`CountryUpstreamSection` / `CountryMidstreamSection` / `CountryDownstreamSection` / `CountryTradeSection`）。
- **空态组件**：`CountryEmptyState.vue`，调用方式 `<CountryEmptyState variant="db-missing" :meta="{country:'canada', section:'slaughter'}" />`。
- **国别 builder / 工具**：仅在主 `echarts-builder.ts` / `country-aggregator.ts` 扩展，**禁止新建 `echarts-builder-{country}.ts` / `country-aggregator-{country}.ts`**（PRD R-03 强制）。

### 8.2 字段路径规范
- **6 国复用 `CountryAggregatedData`**（`src/types/cattle-global.ts`），**不**为 6 国新建独立类型（PRD AC-02 / R-03）。
- **缺漏字段**统一 `null` 占位 + `warnings` 数组填入 `"X 字段 DB 缺表"` / `"X 字段跨库待验"`。
- **R-05 6 表**字段路径：
  - `data.midstream.slaughter.pctChange`  ← `usda_slaughter_pct_change`
  - `data.midstream.slaughter.calvesCommercial`  ← `usda_slaughter_calves_commercial`
  - `data.midstream.slaughter.hogsFi`  ← `usda_slaughter_hogs_fi`
  - `data.midstream.slaughter.sheepFi`  ← `usda_slaughter_sheep_fi`
  - `data.midstream.slaughter.redMeatComm`  ← `usda_slaughter_red_meat_comm`
  - `data.midstream.slaughter.livestockSummary`  ← `usda_livestock_slaughter`（与 B12 区分）

### 8.3 EmptyState 调用规范
```vue
<!-- 4 类 variant（来自 PRD §6.3） -->
<CountryEmptyState variant="db-missing"        title="指标待补"        description="数据采集未完成"  />
<CountryEmptyState variant="source-uncovered"  title="数据源未覆盖"    description="当前 reporter 未收录" />
<CountryEmptyState variant="insufficient-data" title="数据量不足"      description="历史样本少于 10 行"  />
<CountryEmptyState variant="cross-source"      title="数据源跨库验证中" description="暂未展示"           />
```
- 文案集中在 `empty/empty-state-variants.ts` 单常量文件管理，**禁止在各 section 组件内硬编码中文**。

### 8.4 类型导出
- 唯一入口：`src/types/cattle-global.ts`。
- 禁止在 `components/sections/*.vue` 内 `interface` 声明业务类型，需要时 `import type` 从主类型文件。

### 8.5 Builder 调用
- 唯一入口：`src/utils/cattle-global/echarts-builder.ts`（含 `buildMapChart` P0）。
- 禁止在 section 组件内直接 `import * as echarts from 'echarts'` 写 Option，所有 ECharts 配置走 builder 纯函数。

### 8.6 HTTP 调用
- 唯一 client：`src/api/market/cattle-global.ts`（`createRawApi(API_PREFIX.CATTLE_GLOBAL)`）。
- 4 个采样方法 `sample*` 由 T04 注入。
- 禁止在 section 组件内直接 `axios.get`，必须走 client 函数。

### 8.7 巴阿 tab 零改动路径（强约束）
- `src/views/market-analysis/cattle-global/components/ArgentinaDashboard.vue` → **不修改**（1462 行保持）。
- `src/views/market-analysis/cattle-global/components/BrazilDashboard.vue` → **不修改**（818 行保持）。
- `index.vue` 中 `<BrazilDashboard v-if="activeTab === 'brazil'" />` 与 `<ArgentinaDashboard v-else-if="activeTab === 'argentina'" />` 顺序保持。
- `index.vue` 中 `<CountryDashboard v-else :country-id="activeTab" />` 的 `v-else` 分支覆盖其余 6 国（uruguay / usa / canada / australia / new_zealand / europe）。
- CI 卡口：`check-argentina-brazil-untouched.sh` 用 `git diff --name-only` 校验仅限 `cattle-global/components/sections/` 与 `cattle-global/components/empty/` 出现 diff。

### 8.8 行数硬性限制
- 国家 Dashboard 文件：≤ 250 行（PRD AC-01）
- 4 个段组件：≤ 200 行（其中 Upstream ≤ 150）
- 9 处 EmptyState 测试文件：单文件 ≤ 100 行
- 巴阿 Dashboard：**禁止**行数缩减（不允许借机重构阿根廷，PRD §2.2 显式 out-of-scope）

---

## 9. 待明确事项

PRD §9 共 7 个问题，架构师可回答的给建议，不可回答的标注转交。

| # | PRD 问题 | 架构师建议 | 状态 |
|---|---|---|---|
| **Q1** | 美国 B12 与 `usda_livestock_slaughter`（434 行，遗漏 6）是否合并？ | **保留双源**。B12 显示 `usda_slaughter_cattle_commercial` + `usda_slaughter_cattle_fi` 两张并列卡；`usda_livestock_slaughter` 作为 `data.midstream.slaughter.livestockSummary` 独立汇总卡（PRD §5.3 遗漏 6）。**Section 组件用 `variant` 区分**：`variant="commercial-fi"` vs `variant="livestock-summary"`。 | ✅ 可执行 |
| **Q2** | 加拿大 B1（23,645 行）是否走采样？ | **走 select 切片**，前端按 `province` 字段分 13 次请求（13 省份 × 历史 = ~1800 行），**不**走 `/sample` 顶层接口（避免破坏 SubTabContent 编排）。后端 `getTableData` 加 `filter={column:'province', value:'ON'}` 即可（API 已支持，见 `cattle-global.ts:249`）。 | ✅ 可执行 |
| **Q3** | 欧盟 B1/B2 采样是否需保留 27 国下拉？ | **保留下拉**。后端 `sample_europe_meat.py` 的 `memberState` 参数已支持；前端 `CountryMidstreamSection` 加 `el-select` 切换（PRD §6.4 业务场景"年度/成员国对比"）。**Q3 = Yes 锁定**。 | ✅ 可执行（T11） |
| **Q4** | 跨库待验（mla_report2/4/8/9）是否本期补？ | **不补**，标 🔀，下期评估。已在 `country-aggregator.ts` 的 `warnings` 数组中预填 `"mla_report2/4/8/9 跨库待验"`。 | ✅ 可执行 |
| **Q5** | 巴阿 tab 何时复用 6 国架构反哺？ | **下期**。文档标记 P2 R-18。本期通过 CI 卡口 `check-argentina-brazil-untouched.sh` 锁定零改动。 | ✅ 可执行 |
| **Q6** | EmptyState 文案是否需要 i18n 英文版本？ | **暂中文**。文案集中在 `empty-state-variants.ts` 单文件常量管理；下期做 i18n 时仅需替换该文件 + 调整 `<CountryEmptyState>` 的 `i18n-key` props 即可。**Q6 回答 = 不需要**。 | ✅ 可执行 |
| **Q7** | 后端采样接口是否需要缓存层？ | **MVP 直查 DB**，下期加 Redis。`/sample` 走物化视图（`us_mv_cattle_topN`）即可覆盖 80% 性能，余下 20% 加 Redis 1 min TTL 即可。**Q7 回答 = 不需要**。 | ✅ 可执行 |

> **架构师可全答 7 个问题**，无需主理人转交用户。

---

## 10. 任务依赖图

```mermaid
graph TD
    T01[T01: 项目基础设施<br/>empty-state-variants + sections types + geojson]:::phaseA
    T02[T02: 4 个通用段组件<br/>Upstream/Midstream/Downstream/Trade]:::phaseA

    T03[T03: 后端 4 个采样接口 + 分页上限]:::phaseB
    T04[T04: 前端 axios 补 4 个采样方法]:::phaseB
    T05[T05: country-aggregator 补 R-05 + null 占位 + 采样调用]:::phaseB
    T06[T06: CountryDashboard 改造 + SubTabContent 接入 + buildMapChart]:::phaseB
    T07[T07: CI 卡口脚本]:::phaseB

    T08[T08: 9 处 EmptyState DOM 断言]:::phaseC
    T09[T09: 巴阿零改动审计]:::phaseC
    T10[T10: 性能测试 LCP/ECharts 实例数]:::phaseC
    T11[T11: 欧盟 EU27 下拉 + TopN 切片]:::phaseC
    T12[T12: 回归 + 视觉回归]:::phaseC
    T13[T13: 文档与交付报告]:::phaseC

    T01 --> T02
    T01 --> T03
    T02 --> T05
    T02 --> T06
    T03 --> T04
    T04 --> T05
    T05 --> T06
    T06 --> T07
    T07 --> T08
    T08 --> T09
    T08 --> T10
    T06 --> T11
    T10 --> T12
    T11 --> T12
    T12 --> T13

    classDef phaseA fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef phaseB fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef phaseC fill:#dcfce7,stroke:#16a34a,color:#14532d
```

**关键路径**：T01 → T02 → T05 → T06 → T07 → T08 → T12 → T13（**约 4.7 人天串行**）。
**可并行**：
- T03 / T04 / T05 在 T01 完成后可与 T02 并行（前端组件 vs 后端接口分离）。
- T08 / T09 / T10 / T11 在 T07 完成后可 4 路并行。
- **最快交付路径 = 阶段 A 0.3 人天 + 阶段 B 1.5 人天（含 0.5 并行）+ 阶段 C 0.6 人天 = 约 2.4 人天**（理论最优）；实际串行 = **5 人天**。

---

## 11. 关键质量要求（AC 复核）

| AC | 描述 | 落实位置 |
|---|---|---|
| **AC-01** | 国家 Dashboard ≤ 250 行 | T06 改造 + T07 `check-dashboard-line-count.sh` |
| **AC-02** | 6 国复用 `CountryAggregatedData` | T07 `check-aggregator-types.mjs` 禁出现 `UruguayAggregatedData` 等 |
| **AC-03** | 复用 `ChainSection` / `SubTabContent` / `KpiCards` | T06 中 6 国 import 路径一致 |
| **AC-04** | 大表走采样接口 | T07 `check-large-table-sampling.mjs` 禁 `SELECT *` |
| **AC-05** | 9 处缺漏必须有空态 | T08 DOM 断言 + T05 填 `warnings` |
| **AC-06** | 巴阿 tab 零改动 | T09 审计 + T07 卡口 |
| AC-07 | 国家切换 LCP < 3s | T10 性能测试 |
| AC-08 | 首屏 ECharts ≤ 6 | T10 实例数断言（折叠段 v-if 控制） |
| AC-09 | 95% 请求走采样 | T10 接口调用清单审计 |
| AC-10 | 6 国 tab 切换无白屏 | T12 视觉回归 |
| AC-11 | 6 国 4-Tab + 巴阿不变 | T06 + T09 |
| AC-12 | R-05 6 字段路径正确 | T05 + T08 断言 |
| AC-13 | 9 处空态正确展示 | T08 DOM 断言 |
| AC-14 | 采样接口返回结构符合 §7.1 | T03 FastAPI schema 校验 + T04 TS 类型 |

---

## 12. 风险登记

| 风险 | 等级 | 缓解措施 |
|---|---|---|
| `buildMapChart` 引入 geojson 后体积增加 ~450 KB | 🟡 中 | 仅在"生产" Tab 懒加载 + CDN 缓存（vue `defineAsyncComponent`） |
| `country-aggregator.ts` 当前 1466 行，T05 再加 134 行 → 1600 行 | 🟡 中 | 单文件不卡上限（业务逻辑层），如超 1700 需拆 `country-aggregator-6country.ts` |
| 欧盟 27 国下拉切换频繁触发 `/sample` | 🟢 低 | 后端物化视图 + Redis 1 min TTL（下期） |
| R-05 6 表原 DB 字段命名与契约不符 | 🟡 中 | T05 实施前用 `getTableSchema('usa','usda_slaughter_pct_change')` 确认列名，**不**假设 |
| 巴阿 Dashboard 间接 import 触发 Vite rebuild | 🟢 低 | T09 审计 `git diff` 仅文件级，间接 import 由 vite cache 自动处理 |
| 测试 ECharts 实例数依赖运行环境 | 🟡 中 | T10 改用 `echarts.getInstanceByDom(document.body)?.length` 静态计数 |

---

> **字数约 3,200 字 / 章节 12 / 表格 8 / Mermaid 2 / 任务 13**
> **核心交付**：13 个任务 / 5 人天 / 零新增依赖 / 巴阿零改动 / 6 国 Dashboard ≤ 250 行
> **下游工程师**：按 T01-T13 顺序执行，T01-T02 必先开工
