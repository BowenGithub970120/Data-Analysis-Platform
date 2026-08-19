# 进口牛肉分析 — 产地×部位×厂号「每日涨跌统计」视图 设计方案

> 文档定位：仅设计方案 + 任务分解，**不含实现代码**。目标是在 `进口牛肉分析` Tab 下新增第四块视图，展示「针对产地-部位，每个部位不同厂号每天涨跌的数量/比例/极值」。作者：前端架构师（software-architect）｜ 状态：待评审（需确认「待明确事项」）

---

## 0. 背景与现状确认（已读文件）

已阅读并确认的现有实现要点：

- **数据入口**：`useMarketPricesStore().fetchAll(start, end)` 一次性拉全量 `MarketPriceRecord[]`（按 `product_category='牛产品'`），各 composable 自行 `filter + map` 成 `MergedRecord`。Store 有防重复请求（`_fetchPromise`）。
- **两条现有图**：
  - `useSameFactoryPart.ts`（图 C：`SameFactoryPartChart.vue`）— 终筛 = **厂号**（单选），维度=`part`，`chartData` 用 `applyForwardFill` 出「日期×部位」折线。
  - `usePartSpreadArbitrage.ts`（图 B：`PartSpreadArbitrageChart.vue`）— 终筛 = **部位**（单选），维度=`factoryCode`，`chartData` 用 `applyForwardFill` 出「日期×厂号」折线。
- **级联筛选链**（两条图一致）：数据来源(固定 `必孚数据/牧集数据/阿巴圭`) → 供货类型 → 饲养方式 → 产地 → （厂号 | 部位）。下拉选项靠 `extractOptions(records, field)` 逐级收窄。
- **部位归一化**：`normalizePart`(=`normalizePartName`) 与 `extractOptions` 都在 `usePartNameMap.ts`；`MergedRecord` 与 `extractDate` **被两 composable 各自重复定义**（未统一）。
- **前向填充**：`applyForwardFill` 把缺失日期用最近已知值补齐，且把价格 `/1000` 转成 **元/公斤**。
- **导出**：`ImportedBeefTab.vue` 用 `html2canvas` 截取整个 `.imported-beef-tab` 节点导出图片/PDF（父 `index.vue` 也有同名兜底）。新增区块只要在 DOM 内即自动纳入导出。

---

## 1. 实现方案（UI 形态建议）

### 1.1 模块定位与筛选复用

新视图定位为「**涨跌强度监控**」，与现有两张折线图互补（那两张看价格走势，这张看**方向分布 + 极值**）。

- **筛选链完全复用现有级联逻辑**，仅把「终筛维度」从「厂号 / 部位」改为 **「产地（多选）+ 部位（单选）」** 两个选择器并存：
  - 数据来源（隐藏/固定） → 供货类型（多选） → 饲养方式（多选） → 产地（多选） → 部位（单选）。
  - 选定后 `filteredRecords = 产地 ∈ origins ∧ 部位 = part` 的全部 `MergedRecord`。
- 在 `filteredRecords` 内，按 **厂号** 逐日计算涨跌（这就是用户要的「每个部位不同厂号的每日涨跌」）。

### 1.2 视图 A：每日涨跌厂号数（堆叠柱 + 折线 组合图）

- **主坐标轴（堆叠柱状）**：横轴=日期，三根堆叠柱 = 涨(绿)/跌(红)/平(灰) 的厂号数量。
- **次坐标轴（折线）**：叠加一条「上涨比例(%)」或「净涨跌数(netCount)」折线，直观看趋势强弱。
- 复用现有图表壳：`dataZoom`(slider+inside)、`tooltip(trigger:'axis')`、`legend(scroll)`、`xAxis` 日期 MM-DD 截断、网格留白与现有两张图一致。
- 交互：保留「图/表切换按钮」「放大弹窗」「下载图片/CSV」三件套（与 `PartSpreadArbitrageChart.vue` 一致）。

### 1.3 视图 B：每日汇总表 / 卡片

- **表格**（Element Plus `ElTable`，`stripe+border`，`max-height` 可滚动）每行=一天，列： `日期 | 涨 | 跌 | 平 | 合计 | 上涨比例 | 最大涨厂号 | 最大涨额 | 最大跌厂号 | 最大跌额`。
  - 「最大涨额/跌额」显示厂号名 + 绝对金额（元/公斤），鼠标悬停可显示涨跌幅%。
- **顶部卡片（可选）**：展示区间内汇总——平均每日上涨比例、累计净涨天数、全局最大单日涨幅厂号等，让「概览」一眼可见。建议先做表格，卡片作为增强（见任务 T03 优先级）。

### 1.4 复用 / 新增 清单

| 类别 | 项 | 是否复用 | 说明 |
| --- | --- | --- | --- |
| 数据 | `useMarketPricesStore().fetchAll` | ✅ 复用 | 全量拉取，无需新增接口 |
| 工具 | `normalizePart` / `extractOptions` | ✅ 复用 | 来自 `usePartNameMap.ts` |
| 工具 | `extractDate` | ✅ 复用（**建议上提到统一层**） | 见 T01 |
| 工具 | `applyForwardFill` | ⚠️ **不直接复用** | 前向填充会把缺失日算成「持平」，污染涨跌计数。仅借鉴其「(factory,date) 算日均价」思路，新写 `aggregateDailyAverage`（不前向填充） |
| UI | 级联筛选模板 | ✅ 复用 | 以 `PartSpreadArbitrageChart.vue` 为蓝本，终筛改为 origin+part |
| UI | 导出（html2canvas 整页） | ✅ 复用 | 新区块在 DOM 内即自动纳入，无需改导出逻辑 |
| 新增 | `useUptickAnalysis` composable | 🆕 | 筛选链 + 每日涨跌聚合核心算法 |
| 新增 | `useUptickAnalysisChartOptions` | 🆕 | 堆叠柱+折线 option 构造 |
| 新增 | `UptickAnalysisChart.vue` | 🆕 | 第四块视图（筛选+图+表+放大导出） |
| 新增 | 类型/常量/映射层 | 🆕 | `beef/uptick-types.ts`、`beef/uptick-theme.ts`、`beef/merged-record.ts`（见 T01） |

---

## 2. 框架选型与依赖

- **沿用现有技术栈，不引入重框架**：Vue 3 + TypeScript + Element Plus + ECharts（前端纯前端聚合，数据已一次性拉全）。
- **无新增第三方依赖**。其中 `dayjs`（日期）、`echarts`（图表）、`html2canvas`/`jspdf`（导出，父级已装）均已在项目中可用。
- 若后续想做「涨跌阈值高亮/预警」，仍可在现有栈内用 computed 完成，无需新库。

---

## 3. 文件列表（新增 / 修改）

### 新增文件

| 路径 | 作用 |
| --- | --- |
| `src/views/market-analysis/macro-analysis/composables/beef/merged-record.ts` | 统一 `MergedRecord` 类型 + `toMergedRecords(records)` 映射 + `extractDate` + 重导出 `normalizePart`/`extractOptions`（消除现有三处重复，保证部位归一/日期口径一致） |
| `src/views/market-analysis/macro-analysis/composables/beef/uptick-types.ts` | 新视图专用类型：`FactoryDailyPrice` / `DailyUptickSummary` / `UptickChartSource`（composable 与 chart-options 共享） |
| `src/views/market-analysis/macro-analysis/composables/beef/uptick-theme.ts` | 颜色与阈值常量：涨=绿 `#67C23A`、跌=红 `#F56C6C`、平=灰 `#C0C4CC`、持平 epsilon、次坐标轴配置等 |
| `src/views/market-analysis/macro-analysis/composables/useUptickAnalysis.ts` | 核心：级联筛选链 + `filteredRecords` + 每日涨跌聚合 → 产出 `dailySummaries` / `chartSource` |
| `src/views/market-analysis/macro-analysis/composables/useUptickAnalysisChartOptions.ts` | 由 `chartSource` 构造 ECharts 堆叠柱+折线 option |
| `src/views/market-analysis/macro-analysis/components/UptickAnalysisChart.vue` | 第四块视图组件：筛选 UI + 图/表切换 + 放大弹窗 + 图片/CSV 导出 |

### 修改文件

| 路径 | 改动 |
| --- | --- |
| `src/views/market-analysis/macro-analysis/components/ImportedBeefTab.vue` | 新增第四块 `<div class="imported-uptick-section"><Suspense><UptickAnalysisChart/></Suspense></div>`；`defineAsyncComponent` 注册；导出逻辑无需改（整页截取自动包含） |
| `src/views/market-analysis/macro-analysis/composables/useSameFactoryPart.ts` | （可选/T01）改为从 `beef/merged-record.ts` 引入 `MergedRecord`/`extractDate`，移除本地重复定义 |
| `src/views/market-analysis/macro-analysis/composables/usePartSpreadArbitrage.ts` | （可选/T01）同上，移除本地重复定义 |

> 备注：`useSameFactoryPart.ts` / `usePartSpreadArbitrage.ts` 的改动是「消除重复定义」的**低风险重构**，可放在 T01 一并做；若希望把新视图首版影响面压到最小，也可只让新 composable 引用统一层、旧两文件暂不改（后续再重构）。两种都给出，默认推荐做统一层。

---

## 4. 数据结构与接口（TypeScript）

输入沿用现有 `MergedRecord`（建议统一到 `beef/merged-record.ts`）。中间结构与产出如下：

```ts
// —— 沿用 / 统一 ——
export interface MergedRecord {
  dataSource: string
  origin: string
  supplyType: string
  feedingMode: string
  part: string
  factoryCode: string
  price: number // 原始价（元/吨级，与现有一致，前向填充时才 /1000）
  date: string // YYYY-MM-DD
}

// —— 新视图专用（beef/uptick-types.ts） ——

/** 每个厂号、每日的均价（已转 元/公斤，与图表口径一致；不做前向填充） */
export interface FactoryDailyPrice {
  factoryCode: string
  date: string
  avgPrice: number // 元/公斤
}

/** 每日涨跌聚合（核心中间结构，也是表格数据源） */
export interface DailyUptickSummary {
  date: string
  upCount: number // 上涨厂号数
  downCount: number // 下跌厂号数
  flatCount: number // 持平厂号数（含极小变动，见 epsilon）
  totalCount: number // 参与统计厂号数（当日有价且存在对照日）
  upRatio: number // upCount / totalCount
  downRatio: number
  flatRatio: number
  netCount: number // upCount - downCount（净涨跌强度，可正可负）
  maxUpFactory: string // 涨幅最大厂号
  maxUpAmount: number // 对应绝对金额（元/公斤，正值）
  maxUpPct: number // 对应涨幅 %（必填，决策 6）
  maxDownFactory: string
  maxDownAmount: number // 对应绝对金额（负值）
  maxDownPct: number // 对应跌幅 %（必填）
  avgUpAmount?: number // 上涨厂号平均涨额（元/公斤）
  avgDownAmount?: number // 下跌厂号平均跌额（负值）
}

/** 图表数据源（由 dailySummaries 派生，喂给 chart-options） */
export interface UptickChartSource {
  dates: string[]
  upSeries: number[] // 堆叠柱-涨
  downSeries: number[] // 堆叠柱-跌
  flatSeries: number[] // 堆叠柱-平
  upRatioSeries: number[] // 折线-上涨比例(%)（次坐标轴）
}
```

`useUptickAnalysis` 对外暴露（与现有 composable 风格对齐）：

```ts
function useUptickAnalysis() {
  // 筛选状态（沿用级联）
  const origins = ref<string[]>([])      // 多选，默认含「巴西」
  const part = ref<string>('')           // 单选，终端选择器
  const supplyTypes / feedingModes / dataSources // 同现有
  // 派生
  const filteredRecords: ComputedRef<MergedRecord[]>
  const dailySummaries: ComputedRef<DailyUptickSummary[]>
  const chartSource: ComputedRef<UptickChartSource>
  const isFilterReady: ComputedRef<boolean>   // !!part
  // 行为
  function fetchAllRecords(start?, end?)
  // 级联下拉 option（availableSupplyTypes / availableFeedingModes / availableOrigins / availableParts）
}
```

---

## 5. 程序调用流程

### 5.1 时序图

```mermaid
sequenceDiagram
    participant U as UptickAnalysisChart.vue
    participant C as useUptickAnalysis
    participant S as useMarketPricesStore
    participant O as useUptickAnalysisChartOptions
    participant E as ECharts

    U->>C: onMounted → fetchAllRecords(start, end)
    C->>S: fetchAll(start, end)
    S-->>C: MarketPriceRecord[]
    C->>C: toMergedRecords() → MergedRecord[]<br/>(normalizePart / extractDate)
    Note over C: 级联筛选链<br/>数据来源→供货类型→饲养方式→产地→部位
    C->>C: filteredRecords = 产地∈origins ∧ 部位=part
    C->>C: aggregateDailyAverage() 按(factoryCode,date)算日均价
    C->>C: 逐厂号逐日 diff = 今日价 − 对照日价
    C->>C: 汇总 DailyUptickSummary[] + 派生 UptickChartSource
    C-->>U: dailySummaries / chartSource (Computed)
    U->>O: 传入 chartSource → chartOption (Computed)
    O-->>U: EChartsCoreOption (堆叠柱+折线)
    U->>E: setOption(option)
    U->>U: 渲染汇总表（dailySummaries[]）
```

### 5.2 文字版关键算法（设计决策，非实现）

1. **取数 & 映射**：`store.fetchAll` → `toMergedRecords`。
2. **级联过滤**：逐级 `computed` 收窄，终筛得 `filteredRecords`（产地∈origins 且 部位=part）。
3. **每日均价**：在 `filteredRecords` 内按 `(factoryCode, date)` 分组求均值 → `FactoryDailyPrice[]`（**不前向填充**，保留真实缺口）。
4. **逐日涨跌**：对每个厂号，按日期升序，对照日取「上一日历日(默认) / 上一有价日(可选)」的均价，计算 `diff = 今日 − 对照日`。
   - `diff > +epsilon` → 涨；`diff < -epsilon` → 跌；否则 → 平（epsilon 默认按 元/公斤 两位小数，见 `uptick-theme.ts`）。
   - 当日无对照价的厂号：当日不参与该厂的涨/跌/平计数（不计入 `totalCount`）。
5. **每日聚合**：遍历当日有对照的厂号，累计 up/down/flat，算出比例、netCount、maxUp/maxDown（厂号+金额+可选%）。
6. **产出**：`dailySummaries`（表格+卡片）、`chartSource`（图表）。

---

## 6. 任务列表（有序 / 依赖 / 工作量）

> 说明：本项目为**已有仓库的增量功能**，单模块天然只有 1~2 个文件，故对通用模板里「每任务≥3 文件」的硬下限做了务实放宽（仍严格满足更关键的约束：≤5 任务、首个任务为基座、按模块而非按文件拆分、按依赖排序）。T01 为「基座/复用层」。

| Task | 名称 | 涉及文件 | 依赖 | 优先级 | 工作量 |
| --- | --- | --- | --- | --- | --- |
| **T01** | 基座：统一 `MergedRecord` 与映射/日期工具 | `composables/beef/merged-record.ts`(NEW)、`useSameFactoryPart.ts`(MOD)、`usePartSpreadArbitrage.ts`(MOD) | — | P0 | 1d |
| **T02** | 核心：每日涨跌聚合算法 composable + 类型 | `composables/useUptickAnalysis.ts`(NEW)、`composables/beef/uptick-types.ts`(NEW) | T01 | P0 | 1.5d |
| **T03** | 视图：图表配置 + 组件（柱+折线+表+放大导出） | `composables/useUptickAnalysisChartOptions.ts`(NEW)、`composables/beef/uptick-theme.ts`(NEW)、`components/UptickAnalysisChart.vue`(NEW) | T02 | P0 | 2d |
| **T04** | 接入：Tab 容器集成 + 导出纳入 + 联调自测 | `components/ImportedBeefTab.vue`(MOD)、`components/UptickAnalysisChart.vue`(导出钩子微调)、`components/__tests__/UptickAnalysisChart.test.ts`(NEW) | T03 | P1 | 1d |

依赖关系：`T01 → T02 → T03 → T04`（线性链路）。

### 任务依赖图

```mermaid
graph LR
    T01[T01 基座/复用层] --> T02[T02 涨跌聚合算法]
    T02 --> T03[T03 图表配置+组件]
    T03 --> T04[T04 接入Tab+导出+联调]
```

各任务要点：

- **T01**：抽 `MergedRecord` + `toMergedRecords` + `extractDate` 到 `beef/merged-record.ts`，重导出 `normalizePart`/`extractOptions`；旧两 composable 改为引用（低风险重构）。
- **T02**：实现级联筛选链（克隆 `usePartSpreadArbitrage` 的链路并把终筛改成 origin+part）、`aggregateDailyAverage`、`computeDailyUpticks`；产出 `dailySummaries`/`chartSource`；`compareMode` 做成参数（默认 `prevDay`）。
- **T03**：`useUptickAnalysisChartOptions` 输出堆叠柱+折线 option；`UptickAnalysisChart.vue` 复用 `PartSpreadArbitrageChart.vue` 的筛选 UI / 图表壳 / 放大 / 图片·CSV 导出模板，新增汇总表（卡片作为增强可后置）。
- **T04**：`ImportedBeefTab.vue` 增加第四块 `<Suspense>` 区域并 `defineAsyncComponent` 注册；验证整页导出自动包含；联调级联与选项默认值（产地默认含「巴西」、部位默认空→提示「请选择部位」）。

---

## 7. 依赖包列表

**无需新增任何第三方依赖。** 所用能力均已在项目中：

- `vue` / `vue-router` / `pinia`（现有）
- `element-plus`（筛选/表格/弹窗）
- `echarts`（图表）
- `dayjs`（日期）
- `html2canvas` + `jspdf`（导出，父级已装）

---

## 8. 共享知识与跨文件约定

- **`MergedRecord` 单一来源**：统一在 `beef/merged-record.ts` 定义，三处（新 + 旧两 composable）都从它引用，杜绝字段漂移。
- **部位归一化**：一律用 `usePartNameMap` 的 `normalizePart`（`normalizePartName`），不在新文件里另写映射。
- **日期口径**：一律经 `extractDate` 归一为 `YYYY-MM-DD`；图表 x 轴显示截断 `MM-DD`（与现有两张图一致）。
- **价格单位**：涨跌绝对金额统一用 **元/公斤**（与现有折线图 `applyForwardFill` 的 `/1000` 口径一致）；原始 `price` 字段为元/吨级，仅在必要处转换。
- **颜色约定**（`uptick-theme.ts`）：涨=绿 `#67C23A`、跌=红 `#F56C6C`、平=灰 `#C0C4CC`，与 Element Plus 语义色对齐；后续若做预警高亮沿用此板。
- **命名约定**：composable `useUptickAnalysis`、chart-options `useUptickAnalysisChartOptions`、组件 `UptickAnalysisChart`、类型/常量放 `beef/uptick-*.ts`，与现有 `beef/*` 与 `useXxx` 风格一致。
- **导出一致性**：新区块保持在 `.imported-beef-tab` DOM 内，`ImportedBeefTab` 既有整页 `html2canvas` 导出自动覆盖；放大弹窗内单独的「下载图片/CSV」沿用 `PartSpreadArbitrageChart` 写法。
- **数据加载触发**：沿用 `onMounted` + 监听 `cpiStore.displayDateStart/End` 重新 `fetchAllRecords`，与现有两图一致。

---

## 9. 设计决策记录（已确认 ✅ · 2026-08-18）

以下口径已与用户确认，直接约束 T02 算法与表格列定义，原「待明确事项」据此关闭：

1. **涨跌基准 = 上一有价日（prevAvailable）**：`compareMode` 默认 `'prevAvailable'`。对每个厂号按日期升序，对照日取「该日期之前最近一个存在均价的日期」，`diff = 今日均价 − 对照日均价`。缺口日(当日无价)该厂号不参与；对照日缺失(该厂号首日)也不参与计数。
2. **缺失日期不参与涨跌**：聚合用真实日均价，不做前向填充，缺口日不计入 `totalCount`（与决策 1 一致）。
3. **筛选粒度 = 产地单选 + 部位单选**：`origins` 改为单选 `ref<string>('')`（默认值取含「巴西」的产地项），`part` 单选；`filteredRecords = origin === 单值 ∧ part === 单值`。UI 两个均为单选下拉，无需多选逻辑。
4. **金额单位 = 元/公斤、忽略币种**：`price/1000` 转元/公斤，不读 `currency_type`、不换算（与现有两张图一致）。
5. **持平阈值 epsilon**：元/公斤 两位小数（round 后差为 0 即平），沿用 `uptick-theme.ts` 默认。
6. **最大涨/跌展示**：汇总表增加「最大涨厂号涨跌幅%」「最大跌厂号涨跌幅%」两列；`DailyUptickSummary` 的 `maxUpPct` / `maxDownPct` 改为**必填**。
7. **导出**：放大弹窗内提供「本视图单图下载 + CSV 导出」，与现有两张图一致（纳入 T03）。
8. **顶部概览卡片：不做**（暂不实现，可后置）。T03 仅交付图 + 表 + 放大导出三件套。

---

## 附：类图（Mermaid）

```mermaid
classDiagram
    class MergedRecord {
        +string dataSource
        +string origin
        +string supplyType
        +string feedingMode
        +string part
        +string factoryCode
        +number price
        +string date
    }
    class FactoryDailyPrice {
        +string factoryCode
        +string date
        +number avgPrice
    }
    class DailyUptickSummary {
        +string date
        +number upCount
        +number downCount
        +number flatCount
        +number totalCount
        +number upRatio
        +number downRatio
        +number netCount
        +string maxUpFactory
        +number maxUpAmount
        +string maxDownFactory
        +number maxDownAmount
    }
    class UptickChartSource {
        +string[] dates
        +number[] upSeries
        +number[] downSeries
        +number[] flatSeries
        +number[] upRatioSeries
    }
    class useUptickAnalysis {
        +Computed filteredRecords
        +Computed dailySummaries
        +Computed chartSource
        +fetchAllRecords()
    }
    class useUptickAnalysisChartOptions {
        +Computed chartOption
    }
    class UptickAnalysisChart {
        +render filters
        +render chart
        +render summaryTable
    }

    useUptickAnalysis ..> MergedRecord : maps to
    useUptickAnalysis ..> FactoryDailyPrice : aggregates
    useUptickAnalysis ..> DailyUptickSummary : produces
    useUptickAnalysis ..> UptickChartSource : derives
    useUptickAnalysisChartOptions ..> UptickChartSource : consumes
    useUptickAnalysisChartOptions ..> UptickAnalysisChart : options for
    UptickAnalysisChart ..> useUptickAnalysis : uses
```
