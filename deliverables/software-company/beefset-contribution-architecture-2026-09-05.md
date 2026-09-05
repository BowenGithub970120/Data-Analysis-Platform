# 件套价值构成分析 — 架构设计

| 项       | 值                                                                                  |
| -------- | ----------------------------------------------------------------------------------- |
| 文档类型 | 架构设计 + 任务分解（规划阶段，不写实现代码）                                       |
| 语言     | 简体中文                                                                            |
| 需求日期 | 2026-09-05                                                                          |
| 上游输入 | `deliverables/software-company/beefset-contribution-prd-2026-09-05.md`（许清楚 PM） |
| 撰写     | 高见远（架构师）                                                                    |
| 状态     | 待用户过目 / 供工程师实现                                                           |
| 落盘路径 | `deliverables/software-company/beefset-contribution-architecture-2026-09-05.md`     |

> 本文档为**规划产出**，不含实现代码。所有代码引用均以当前仓库实际行号为准（基于 2026-09-05 代码状态阅读后标注），可直接对照核查。

---

## 0. 用户已拍板口径（直接采用，不再抛回用户）

| # | 口径 | 定案值 |
| --- | --- | --- |
| D1 | 现有套利图改动 | **零改动**（PRD Q9 选①）。`BeefSetArbitrageChart.vue` 视觉/行为/代码均不变。 |
| D2 | 缩放口径 | **逐点对齐到件套价**（非 PRD 推荐的全期中位数法）。每期 `k_t = setPrice_t / synthPrice_t`（两者都有效时），使对齐后合成价 ≡ 件套价。**不做残差套利空间分析**，两图语义分离。 |
| D3 | 主视图 | **占比模式**。`share_{i,t} = contrib_{i,t} × k_t / setPrice_t`。 |
| D4 | 需求最终形态 | 一张新图，放在件套套利图**正下方独立区块**。可切换「占比（主）/ 绝对金额对齐（辅）」两种模式。 |
| D5 | 图表类型 | 由架构师定案（见 §2.4）。 |
| D6 | 时间粒度 | 日频，不加周/月聚合（P2 可选）。缺失/前向填充段需有标注（P1，可砍）。 |

### ⭐ D3 的数学事实（架构红线，实现必须遵守）

由于 `k_t × synthPrice_t = setPrice_t`，有：

```
share_{i,t} = contrib_{i,t} × k_t / setPrice_t
            = contrib_{i,t} / synthPrice_t        ← 恒等，与 k、与件套价均无关
```

即：**占比本质 = 单品对整套散件合成总价的结构占比**。因此：

- **实现时禁止把缩放系数 k 硬编码进占比计算**（会引入无谓误差，且数学上占比与 k 无关）。
- k 只用于「绝对金额视图」里把堆叠顶面拉到件套价水平（`alignedContrib_{i,t} = contrib_{i,t} × k_t`，堆叠 Σ = setPrice）。
- 新增图在占比模式下与「残差/缩放口径」彻底解耦 —— 这正是现有套利图可以不动、两图语义分离的根本原因。

---

## 1. 实现方案总览

### 1.1 需求三动作的落点

| PRD 动作 | 落点 | 方式 |
| --- | --- | --- |
| 动作1：单品合成八件套（synthPrice） | **已实现** | 沿用 `chartData` 内循环 |
| 动作2：逐点对齐 `k_t` | 新增 | 在**共享中间序列**派生 `k_t`，仅用于绝对金额模式 |
| 动作3：8 单品价值构成占比随时间的演化 | 新增 | 新图 `BeefSetContributionChart.vue` + 新 option composable |
| 附带：数据共用 | 新增 | 模块级 `_shared` 单例（见 §3 定案） |

### 1.2 技术难点与框架选型

| 难点 | 判断 | 对策 |
| --- | --- | --- |
| 核心难点 A：**状态分裂** | `useBeefSetArbitrage.ts` 的 `origins/setFactoryCodes/setParts/setConfigs/activeSetId` 全部是实例内 `ref`（`:99-131`），二次 `useBeefSetArbitrage()` 会各自独立 → 用户在套利图切「七件套」，构成图仍显示「八件套」= 功能 bug | **模块级 `_shared` 单例**（见 §3 方案 iv 定案） |
| 核心难点 B：**零新增请求 + 共享一次全量前端变换** | store `main.ts:36-59` 已兜住网络重复；真实代价是 CPU/内存的重复 map/filter（26 万条级）与 localStorage 写竞争 | 单例化后，两个组件共享**同一份 `refs` + 同一份 computed 依赖链**，全量变换只算一次 |
| 核心难点 C：**贡献字段放哪** | `chartData` 被 `BeefSetArbitrageChart.vue:497-505` `deep:true` watch → **禁止**往其数组项塞字段 | 抽出纯函数 `buildDailySeries` 返回完整中间行，`chartData` 与新增 `contributionData` 均由它派生（见 §2.1） |
| 图表类型可读性 | 日频约 250 点堆叠：柱状 vs 面积 | 选**堆叠面积**（见 §2.4） |

**技术栈**：沿用项目现状 —— Vue 3.5 + `<script setup lang="ts">` + Element Plus + ECharts 6 + dayjs。不引入任何新框架（依赖零新增，见 §6）。

**架构模式**：沿用项目「composable + 模块级单例」范式（`useBeefMarketAnalysis.ts:165-187` 已用 `_shared` 单例解决 CPI/海外市场双 tab 重复拉取；`store/market-prices/main.ts:26-43` 用模块级 `_fetchPromise` + 日期范围缓存防重）。**不**引入 provide/inject（`macro-analysis` 全目录零 provide/inject 先例），**不**引入 store（局部图表家族 UI 状态，提 store 是过度设计）。

---

## 2. 详细设计

### 2.1 数据流总览

```
                        useBeefSetArbitrage()          ← 模块级单例，两组件拿同一份
                              │
                              ▼
                    ┌─ 状态 refs（origins/setConfigs/... activeSetId）
                    │
                    ▼
        buildDailySeries(纯函数, 无副作用) ─────► dailySeries: ComputedRef<DailyContributionRow[]>
                    │                                  （完整中间行：含逐部位贡献、k、填充标记）
                    │                                        │
                    │          chartData: ComputedRef<ArbitrageChartData[]>
                    │            （仅映射 6 字段，形状零变更）
                    │                                        │
                    ▼                                        ▼
         BeefSetArbitrageChart（现有，零改动）        BeefSetContributionChart（新增）
                消费 chartData                            消费 contributionData(=dailySeries)
```

- Vue computed 有缓存：`chartData` 与 `contributionData` 都读 `dailySeries.value`，同一依赖链**只真正计算一次**。
- `chartData` 输出形状**与现在完全一致** → 现有图 / 表格 / CSV **零风险**。
- 新字段（partContribs/k/完整度）只存在于 `dailySeries`，套利图组件根本看不到 → 红线 4 满足。

### 2.2 数据结构与接口（核心 TS 类型）

类型统一放在 `useBeefSetArbitrage.ts` 导出（与 `ArbitrageChartData` 同处，PRD OQ-2 倾向，定案采用）。

```ts
/** 现有行：形状零变更（勿加字段） */
export interface ArbitrageChartData {
  date: string
  setPrice: number | null // 2 位四舍五入 元/公斤（保持现值口径）
  synthPrice: number | null // 2 位四舍五入 元/公斤
  spread: number | null
  isSetFilled: boolean
  isSynthFilled: boolean
}

/**
 * 完整中间行：chartData 与 contributionData 的共同源。
 * partContribs 使用【未取整原始精度】计算，避免把 2 位舍入误差放大进占比/对齐。
 */
export interface DailyContributionRow {
  // —— 与 chartData 对齐的公共字段（保证两图日期/索引 1:1） ——
  date: string
  setPrice: number | null // 同现值口径（2 位）→ 供展示
  synthPrice: number | null
  spread: number | null
  isSetFilled: boolean
  isSynthFilled: boolean
  // —— 新增 ——
  /** 逐部位加权贡献 元/公斤（原始精度）。整日合成不可用 → null */
  partContribs: Record<string, number> | null
  /** 件套成品均价 元/公斤（原始精度，未 toFixed） */
  setPriceRaw: number | null
  /** 散件合成总价 元/公斤（原始精度） */
  synthTotalRaw: number | null
  /** 逐点对齐系数 k_t = setPriceRaw / synthTotalRaw（两者均有效且 >0 时） */
  k: number | null
  /** 当日被前向填充的部位名（用于完整度/遮罩，P1 消费） */
  filledParts: string[]
}
```

**纯函数签名**：

```ts
export interface BuildDailySeriesParams {
  /** 件套成品候选（= 现 sharedFilteredRecords，四级筛选后） */
  setRecords: ReadonlyArray<{ date: string; part: string; factoryCode: string; price: number }>
  /** 散件合成候选（= 现 recordsByDataSourceAndOrigin，两级筛选后） */
  synthRecords: ReadonlyArray<{ date: string; part: string; factoryCode: string; price: number }>
  /** 当前激活件套配置（含 parts + factoryCodes + weight） */
  activeConfig: SetConfig
}

export function buildDailySeries(params: BuildDailySeriesParams): DailyContributionRow[]
```

- 逻辑从 `useBeefSetArbitrage.ts:282-393` 提取：按日期分组 → 前向填充（`lastKnownPartPrices` / `lastKnownSetPrice`）→ 逐部位加权 → 合成总价 → 缺任一部落且无历史值时整日合成不可用（保持 PRD Q7 选①现状）。
- **缺失日决策（定案）**：沿用现有「整日丢弃」语义 —— 当日 `setPrice` 与 `synthPrice` 均为 null 则该日**不进序列**（与 `chartData` 现行为一致）；但当日「有价但合成不可用」的行**保留**，`synthPrice/synthTotalRaw = null、partContribs = null`，让 ECharts 在此断点空开。这保证两图 x 轴日期与索引 1:1 对齐。
- `setPriceRaw/synthTotalRaw` 取未 `toFixed` 原始精度；`chartData.setPrice/synthPrice` 仍是现口径 2 位 —— 新老两图数值表现不变。

### 2.3 共享方案定案（方案对比打分）

**候选**：

- (i) 提升到父组件 `ImportedBeefTab` 共享实例 + props 下发（PM 原推荐）
- (iv) 模块级 `_shared` 单例：状态 ref + Promise/日期去重全部模块级化，composable 返回 API 形状不变 —— **主理人倾向**
- (v) 其他更优（provide/inject、提 store、外部消息总线等）

**结论：定案采用 (iv) 模块级 `_shared` 单例（细化版）**。

打分（每项 0–5）：

| 判据（权重） | (i) props 提升 | (iv) 模块单例 | (v-1) provide/inject | (v-2) 提 store | 说明 |
| --- | --- | --- | --- | --- | --- |
| D1 现有图零改动（40%） | 0 | **5** | 0 | 5 | (i) 必须给 1072 行 `BeefSetArbitrageChart.vue` 加 props 接收并去掉自建实例，属结构性改动，直接违反用户红线；(v-1) 同样要求现有图改 inject |
| 消除状态分裂（30%） | 5 | **5** | 5 | 5 | 三者都能共享，但 (i) 需改现有图 |
| 与既有范式一致/学习成本（10%） | 3 | **5** | 2 | 2 | `useBeefMarketAnalysis` 已有 `_shared` 模块单例先例；(v-1) 全目录零 provide/inject；(v-2) 引入全局 store 语义过重 |
| 懒加载保持（10%） | 2 | **5** | 5 | 5 | (i) 会迫使 `ImportedBeefTab` 在 setup 期就创建实例拉数（父组件实例化早于懒加载子图） |
| 局部 UI 状态不放全局（10%） | 5 | **5** | 5 | **0** | `setConfigs` 是 `shallowRef` 深嵌套局部状态（`:94` 特意避开深度代理），提 store 与该优化冲突 |
| **加权总分** | **2.6** | **5.0** | **2.9** | **3.9** | (iv) 最优 |

**否决理由摘要**：

1. **(i) 不可行** —— 用户红线 D1 = 套利图零改动；(i) 的本质是要给现有 1072 行组件加 props 且移除其内部 `useBeefSetArbitrage()`，改动面过大且不可逆风险高。
2. **(v-1) provide/inject 否决** —— 全 `macro-analysis` 目录零 provide/inject 先例，为局部需求开新范式不值；且同样要改现有图。
3. **(v-2) 提 store 否决** —— 件套筛选状态是本图表家族局部 UI 状态，非跨页领域状态；`setConfigs` 深嵌套结构放 Pinia 与现有 `shallowRef` 性能决策冲突。
4. **(iv) 成立** —— 与 `useBeefMarketAnalysis._shared` 完全同构，符合仓库既有范式；懒加载保持（首次 `useBeefSetArbitrage()` 调用时惰性创建，正好发生在首个使用它的图表挂载时）；现有图**文件零改动**；返回契约通过「只增不减」保持兼容。

### 2.4 图表类型定案：堆叠面积图（stacked area）

在约 250 个日频数据点、容器宽 ~800-1000px 下：

| 类型 | 判定 |
| --- | --- |
| 堆叠柱状 | ❌ 250 柱 × 8 段 ≈ 每柱 3-4px，段边界不可辨 |
| 8 条折线不堆叠 | ❌ 交叉后看不出构成 |
| 多条 `stack:'total'` 折线带 `areaStyle`（堆叠面积） | ✅ **定案** |
| 100% 堆叠面积（占比模式） | ✅ Y 轴 0–100% 常量上限，结构迁移清晰 |

**结论**：占比模式与绝对金额模式都使用 `type: 'line', stack: 'total', areaStyle: {}`（配 `symbol:'none'`）的堆叠面积。

- **系列顺序**：按**权重从大到小自底向上**（大权重在底部，顶面平滑、面积不塌方）。底部权重顺序必须在 option 中固定下来 —— 从 `setConfigs` 里当前 `activeSetId` 的 `parts` 按 `weight` 降序得到。
- **配色**：复用 `composables/beef/chartColors.ts` 的 `CHART_COLORS`（低饱和多 series 友好），按上述权重降序序列对应取色。PRD OQ-4 定案：复用该文件。
- **件套成品价折线叠加**（仅绝对金额模式，P0 附带）：单折线叠于堆叠之上，**仅作总额比较**（PRD §1.E 边界）：堆叠顶面 = 对齐后合成价 = 件套价，两者重合是预期现象而非 bug。占比模式**不叠**件套线（占比与件套价无关，叠线会误导）。
- **数据可用性观感**：绝对金额模式只有 `k !== null` 的日子才有堆叠（即当日散件合成与件套成品都有效）；占比模式只要有 `partContribs` 就有堆叠。两模式日期轴一致、个别日空开。

### 2.5 新增 option composable 设计

新文件 `src/views/market-analysis/macro-analysis/composables/useBeefSetContributionChartOption.ts`（参照 `useBeefSetArbitrageChartOption.ts` 外提范式；对比例子 `usePartSpreadArbitrageChartOptions` 的 computed option 风格）。

```ts
export interface ContributionViewMode {
  viewMode: Ref<'share' | 'amount'>
}

export function useBeefSetContributionChartOption(
  contributionData: ComputedRef<DailyContributionRow[]>, // = useBeefSetArbitrage 的 contributionData
  activeSetName: ComputedRef<string>,
  viewMode: Ref<'share' | 'amount'>,
  // 部位序列 + 权重（来自当前 activeConfig.parts 按 weight 降序）
  partsMeta: ComputedRef<Array<{ part: string; weight: number }>>
): {
  chartOption: ComputedRef<Record<string, unknown>>
  // P1 可砍：dataZoom 与套利图联动需要的控制器引用
}
```

**内部纯派生（放 composable，便于单测）**：

```ts
/** 占比序列：value = row.partContribs[part] / row.synthTotalRaw * 100（不乘 k，不除 setPrice） */
export function toShareSeries(row: DailyContributionRow | undefined, part: string): number | null

/** 绝对金额对齐序列：value = row.partContribs[part] * row.k */
export function toAlignedAmountSeries(
  row: DailyContributionRow | undefined,
  part: string
): number | null
```

- 两种模式都从 `contributionData` 派生，**不互相污染**，可单测。
- **`k` 显式展示**（继承 PRD R3 精神、适配逐点口径）：绝对金额模式浮动面板显示「最近有效日对齐系数 k = x.xxx」并在 tooltip 每日显示当日 `k`；占比模式标注「占比口径与缩放无关」（数学上对 k 不敏感，PRD OQ-3 处理：占比下不误导展示 k，只放说明）。
- 返回 `chartOption` 为 `ComputedRef`（参照 `usePartSpreadArbitrageChartOptions`），组件 watch 该 option 而非深 watch 数据源（避免深 watch 放大）。

### 2.6 新图组件 + 挂载点

**新文件** `src/views/market-analysis/macro-analysis/components/BeefSetContributionChart.vue`

- `<script setup lang="ts">`：内部调用 `useBeefSetArbitrage()`（**与套利图同拿单例**），取 `arbitrage.contributionData.value`、`arbitrage.setConfigs.value`、`arbitrage.activeSetId.value` 计算标题与 `partsMeta`（权重降序）。
- 通过 `useBeefSetContributionChartOption(contributionData, activeSetName, viewMode, partsMeta)` 得 `chartOption`。
- ECharts 生命周期仿 `PartSpreadArbitrageChart.vue:318-421`（init/resize/dispose、watch `chartOption` 浅比较触发 setOption）。**严禁**对 `contributionData`/`chartData` 做 `deep:true` watch。
- 交互：件套规格选择、筛选、配置弹窗**均不重复放** —— 这些控件全部在套利图组件内并操作共享单例 refs，构成图通过共享 `contributionData` 自动同步（R6 零代码联动）。
- 状态：`loading`（共享）骨架 / 空数据提示；默认 viewMode = 'share'。
- 视图中包含模式切换（`ElRadioGroup`：占比 / 绝对金额）与图表区；放大/CSV 等为 P1（可砍）。

**修改** `src/views/market-analysis/macro-analysis/components/ImportedBeefTab.vue`

在 `.imported-arbitrage-section` 之后、`.imported-part-spread-section` 之前新增区块（参照现有 section 结构、`margin-top: 16px`）：

```
<div class="imported-contribution-section">
  <BeefSetContributionChart />
</div>
```

并用 `defineAsyncComponent(() => import('./BeefSetContributionChart.vue'))` 懒加载（沿用 `:47` 同款模式），保持首屏 chunk 不膨胀。**新增子图自动被整 tab html2canvas 导出覆盖**（ImportedBeefTab 现有 `captureTabAsCanvas` 捕获 `.imported-beef-tab` 整容器，无需额外接线）。

### 2.7 单例细化实现要点（回答主理人专项问题）

**问题 1：`onMounted` / `watch(cpi displayDate)` 二次注册怎么防？**

采用「模块级 `_inited` 守卫 + 请求级去重」双层：

- 模块顶层放 `_shared` 单例对象（仿 `useBeefMarketAnalysis`），内含全部状态 refs、`fetchAllRecords`、以及守卫 `_shared._inited` / `_shared._fetchPromise` / `_shared._cachedStart/_cachedEnd`。
- `useBeefSetArbitrage()` 每次调用都返回同一份单例的 refs/computed（**composable 内不再自建新 refs**）。首次调用惰性创建状态 + 注册只执行一次的持久化 watch（见问题 3）。
- `onMounted` 加载逻辑**保持由组件挂载驱动**（不能靠一次性模块 flag 跳过，否则路由离开再进入会漏加载）——用 `_inited + _fetchPromise` 兜底：每次挂载调用 `fetchAllRecords()`，函数内先查 `_fetchPromise`（并发 piggyback）与 `_cachedStart/_cachedEnd`（范围命中直接 return），因此两个子组件同 tick 挂载也**只真正执行一次网络 + 一次全量前端变换**。
- `watch(cpiStore.displayDateStart/End)` 由两个组件各自持有（同一数据源、日期一变都去调），但同样被 `_fetchPromise`/范围缓存收敛 → 不会重复全量 map。**注意**：新组件内的日期 watch 不写网络，只触发共享 `fetchAllRecords`；与 PRD 红线 3 的关系是——红线 3 禁止「子组件各自 watch 触发各自实例的加载」；单例下 watch 汇聚到同一份去重函数，安全。

**问题 2：localStorage 初始化读一次？**

- `_shared` 惰性创建时（首次 `useBeefSetArbitrage()`）从 localStorage **统一读一次**并归一化 `setConfigs`（`:112-128` 现有逻辑上移模块层）。第二次组件调用不再重复 `JSON.parse`。
- 现有代码里 `normalizePartName`/`SIF42` 迁移也只在初始化执行一次。

**问题 3：watch 持久化回调是否重复注册？**

- 现有 `:449-465` 五个持久化 watch（dataSources/origins/setFactoryCodes/setParts/activeSetId）若两组件各注册一份会**重复写 localStorage**。处理：把这些 watch **只在模块 `_shared` 初始化时注册一次**（模块级顶层变量承载，不随组件卸载销毁）。这样任意组件改 ref → 唯一一次持久化；组件卸载/重新挂载也不会丢持久化。

**问题 4：loading / error 两实例共享是否可接受？**

- **应共享**。两者消费同一数据源；共享后第一次加载两个图同时显示骨架，加载失败两图一致报错，避免状态不一致误导。
- 若未来某组件希望「局部不阻塞」（如只在自身区域显示 loading），可读单例 ref 后再本地复制 —— 但当前不需要。

**问题 5：现有组件对返回 ref 的写操作（如 `arbitrage.setParts.value = x`）是否仍正常？**

- 正常。单例化后 `arbitrage.origins/setFactoryCodes/setParts/setConfigs/activeSetId` **仍是同一批 refs 对象**，套利图组件 `v-model` / `saveConfig` 写 ref 即改共享状态，computed 依赖链自动重算，两图同步刷新。**返回对象形状只增不减**（新增 `contributionData` 等），套利图只取它认识的键，其余不受影响。

### 2.8 数据完整度标注（P1，可砍）

- 从 `contributionData` 统计：非填充日占比 = `(总数 - 当日有任一 filledParts 或 isSynthFilled 的日数) / 总数`，浮动面板显示「数据完整度 XX%」。
- 图内对连续 `isSynthFilled === true`（或 `filledParts.length > 0`）区间叠加淡色 `markArea` 遮罩。
- 验收（若做）：遮罩区间与填充日一一对应；完整度数值 = 非填充点数 / 总点数。

---

## 3. 文件清单

| 类型 | 相对路径 | 职责 / 改动 |
| --- | --- | --- |
| ✅ 新增 | `src/views/market-analysis/macro-analysis/components/BeefSetContributionChart.vue` | 新构成图组件：模式切换、图表渲染、loading/empty、挂载由 ImportedBeefTab 懒加载 |
| ✅ 新增 | `src/views/market-analysis/macro-analysis/composables/useBeefSetContributionChartOption.ts` | 新构成图 option 构建：占比/绝对金额两模式 series、件套线（仅绝对）、tooltip、dataZoom、k 显示 |
| ✅ 新增 | `src/views/market-analysis/macro-analysis/composables/__tests__/useBeefSetContributionChartOption.test.ts` | option 纯派生单测（占比不乘 k、绝对对齐顶面=setPrice、序列顺序） |
| ✅ 新增（可选，若做 P1 完整度） | （复用上面组件/option，无额外新文件） | — |
| ✏️ 修改 | `src/views/market-analysis/macro-analysis/components/ImportedBeefTab.vue` | 插入新 section + `defineAsyncComponent` + `.imported-contribution-section` 样式 |
| ✏️ 修改 | `src/views/market-analysis/macro-analysis/composables/useBeefSetArbitrage.ts` | 核心改造（见下「改哪些行」） |
| ✏️ 修改（新增测试） | `src/views/market-analysis/macro-analysis/composables/__tests__/useBeefSetArbitrageContribution.test.ts` | `buildDailySeries` 纯函数 + 单例语义单测 |
| 🔒 只读 | `src/views/market-analysis/macro-analysis/components/BeefSetArbitrageChart.vue` | **零改动**（回归验证：不可被本次改动污染） |
| 🔒 只读 | `src/views/market-analysis/macro-analysis/composables/useBeefSetArbitrageChartOption.ts` | 现有 6 字段 option 契约，零改动 |
| 🔒 只读 | `src/store/modules/market-prices/main.ts` | store 已有防重缓存，本次不改 |
| 🔒 只读 | `src/views/market-analysis/macro-analysis/composables/beef/chartColors.ts` | 复用 `CHART_COLORS` |

### 3.1 `useBeefSetArbitrage.ts` 修改明细（逐行意图，避免模糊「重构」）

| 现文件锚点 | 改动 | 为什么 |
| --- | --- | --- |
| `:10-87`（类型区） | 新增导出 `DailyContributionRow` / `BuildDailySeriesParams` 接口 | 中间行结构供新图消费、供单测引用；不改 `ArbitrageChartData` |
| `:89-137`（状态声明区） | 把这些 refs 提升为模块级 `_shared` 单例的字段；`useBeefSetArbitrage()` 每次返回同一批 refs | 消除状态分裂；保留 shallowRef 性能决策 |
| `:112-128`（localStorage 归一化 configs） | 上移模块初始化，只执行一次 | localStorage 只读一次；SIF42/名称迁移只做一次 |
| `:141-193`（fetchAllRecords） | 加 `_shared._fetchPromise` piggyback + `_cachedStart/_cachedEnd` 范围缓存 | 两个组件挂载/日期 watch 汇聚成一次网络+一次前端变换 |
| `:261-396`（chartData computed） | 拆为：`dailySeries = computed(() => buildDailySeries(...))` + `chartData = computed(() => dailySeries 映射 6 字段)`；新增导出 `contributionData` | 完整中间行只算一次；chartData 形状零变更；新字段不进 chartData 数组项（红线 4） |
| `:282-393`（内层聚合循环） | 提取为模块级纯函数 `buildDailySeries` | 无副作用可单测；逻辑不重复 |
| `:435-446`（onMounted + 日期 watch） | 保留触发语义，但收敛到共享 `fetchAllRecords`（被去重兜底）；新增图组件同样调用单例即自动触发 | 防二次注册重复请求；同时保住「离开路由再进入能重新加载」 |
| `:448-465`（持久化 watch） | 只随模块 `_shared` 初始化注册一次（模块级承载，不随组件卸载销毁） | 避免两组件重复写同一批 localStorage key |

---

## 4. 类图（Mermaid classDiagram）

```mermaid
classDiagram
    direction LR

    class SetPartConfig {
        +part: string
        +factoryCodes: string[]
        +weight: number
    }
    class SetConfig {
        +id: string
        +name: string
        +matchKeywords: string[]
        +parts: SetPartConfig[]
    }
    class ArbitrageChartData {
        +date: string
        +setPrice: number | null
        +synthPrice: number | null
        +spread: number | null
        +isSetFilled: boolean
        +isSynthFilled: boolean
    }
    class DailyContributionRow {
        +date: string
        +setPrice: number | null
        +synthPrice: number | null
        +spread: number | null
        +isSetFilled: boolean
        +isSynthFilled: boolean
        +partContribs: Record~string, number~ | null
        +setPriceRaw: number | null
        +synthTotalRaw: number | null
        +k: number | null
        +filledParts: string[]
    }
    class BeefSetArbitrageModule {
        <<module _shared singleton>>
        +loading: Ref~boolean~
        +error: Ref~string | null~
        +origins: Ref~string[]~
        +setFactoryCodes: Ref~string[]~
        +setParts: Ref~string[]~
        +setConfigs: Ref~SetConfig[]~
        +activeSetId: Ref~string~
        +dailySeries: ComputedRef~DailyContributionRow[]~
        +chartData: ComputedRef~ArbitrageChartData[]~
        +contributionData: ComputedRef~DailyContributionRow[]~
        +fetchAllRecords(start?, end?): Promise~void~
        +_inited/_fetchPromise/_cachedStart/_cachedEnd: internal guards
    }
    class BeefSetArbitrageChart {
        +arbitrage: BeefSetArbitrageModule (same singleton)
        +chartData computed (6 fields)
        +watch(chartData, deep: true)
    }
    class BeefSetContributionChart {
        +arbitrage: BeefSetArbitrageModule (same singleton)
        +viewMode: Ref~'share' | 'amount'~
    }
    class useBeefSetContributionChartOption {
        +chartOption: ComputedRef~Record~string, unknown~~
    }

    SetConfig "1" *-- "many" SetPartConfig
    BeefSetArbitrageModule --> DailyContributionRow : dailySeries emits
    BeefSetArbitrageModule --> ArbitrageChartData : chartData emits (mapped subset)
    BeefSetArbitrageChart ..> BeefSetArbitrageModule : uses (no code change)
    BeefSetContributionChart ..> BeefSetArbitrageModule : uses same singleton
    BeefSetContributionChart ..> useBeefSetContributionChartOption : derives option
    useBeefSetContributionChartOption --> DailyContributionRow : reads contributionData rows
```

---

## 5. 数据流时序（Mermaid sequenceDiagram）

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant TAB as ImportedBeefTab
    participant C1 as BeefSetArbitrageChart(现有)
    participant C2 as BeefSetContributionChart(新增)
    participant MOD as useBeefSetArbitrage 模块 _shared
    participant STORE as market-prices store

    U->>TAB: 切到「进口牛肉分析」tab
    TAB->>C1: 挂载（懒加载）
    TAB->>C2: 挂载（懒加载，插在套利图正下方）
    C1->>MOD: useBeefSetArbitrage()（首次 → 惰性创建 _shared，注册持久化 watch）
    C2->>MOD: useBeefSetArbitrage()（返回同一单例 refs/computed）
    MOD->>STORE: fetchAllRecords(start,end)（_fetchPromise 去重）
    STORE-->>MOD: allRecords（网络仅一次）
    MOD->>MOD: 全量 filter/map 一次（_cachedStart/_cachedEnd 命中后跳过）
    Note over MOD: 三级 computed 链：dailySeries → chartData(6字段) / contributionData
    C1->>MOD: 读取 chartData（deep watch 渲染套利图，行为不变）
    C2->>MOD: 读取 contributionData + setConfigs/activeSetId
    C2->>MOD: viewMode='share' → 占比=partContribs/synthTotalRaw*100（不乘k）
    Note over C2: 切换到绝对金额 → 每点 ×k_t 对齐，堆叠顶面=setPrice
    U->>C1: 切件套规格（八→七）/ 配置弹窗保存权重
    C1->>MOD: activeSetId.value / setConfigs.value 写共享 ref
    MOD-->>C1: chartData 重算 → 套利图刷新
    MOD-->>C2: contributionData 重算 → 构成图同步刷新（零代码联动）
```

---

## 6. 任务列表（有序，含依赖与验收）

> 工程实现顺序 = 任务编号顺序。T01-T03 为 P0 主链，T04 为 P1 可砍增强，T05 收口。

### T01 数据层基座：单例化 + contributionData + 纯函数（P0）

- **文件**：修改 `src/views/market-analysis/macro-analysis/composables/useBeefSetArbitrage.ts`；新增 `src/views/market-analysis/macro-analysis/composables/__tests__/useBeefSetArbitrageContribution.test.ts`；只读验证 `components/BeefSetArbitrageChart.vue` / `store/modules/market-prices/main.ts`。
- **依赖**：无（根任务）。
- **内容**：§2.7 单例细化全部落地 —— `_shared` 模块单例（状态提升、持久化 watch 单次注册、`_fetchPromise`/范围缓存去重）、`buildDailySeries` 纯函数提取、`DailyContributionRow`/`BuildDailySeriesParams` 导出、`chartData` 拆为 6 字段映射、新增导出 `contributionData`。
- **验收**：
  1. `pnpm type-check` EXIT=0、`pnpm lint`（`eslint src/`）EXIT=0。
  2. `useBeefSetArbitrage()` 返回值形状对套利图组件**只增不减**（编译期即可验证；跑一次现有页面上套利图正常）。
  3. 单测：`buildDailySeries` 覆盖「正常日 / 缺日丢弃 / 前向填充标记 / 无历史缺失 break / setPrice 与 synthPrice 均为 null 不进序列」；断言与现有 chartData 输出口径一致（6 字段对象不含新字段）。
  4. 打开 tab，`getMarketPrices` 请求次数与改造前一致。
  5. 手动：套利图切「七件套」，通过 DevTools 观察共享 `activeSetId` 被构成图读取到（T01 阶段构成图尚未建，可先 console/临时验证点，最终由 T03 验收）。

### T02 构成图 option composable（P0）

- **文件**：新增 `src/views/market-analysis/macro-analysis/composables/useBeefSetContributionChartOption.ts`；新增 `src/views/market-analysis/macro-analysis/composables/__tests__/useBeefSetContributionChartOption.test.ts`；只读 `composables/beef/chartColors.ts`。
- **依赖**：T01。
- **内容**：两模式 series 派生 + option 组装（占比=不乘 k；绝对=乘 k_t 对齐；系列按权重降序；tooltip/dataZoom/legend；绝对模式浮动面板显示最近 k）。
- **验收**：
  1. 单测断言：`toShareSeries` 不依赖 `k`；`toAlignedAmountSeries` 顶面合计 = `setPrice`（±0.01）；`toShareSeries` 每行合计 ≈ 100（±0.1）。
  2. series 顺序 = `partsMeta` 传入的权重降序；legend/tooltip 名含部位 + 权重百分比。
  3. `chartOption` 为纯派生（不深 watch 数据源）。

### T03 构成图组件 + tab 挂载（P0）

- **文件**：新增 `src/views/market-analysis/macro-analysis/components/BeefSetContributionChart.vue`；修改 `src/views/market-analysis/macro-analysis/components/ImportedBeefTab.vue`；只读回归 `components/BeefSetArbitrageChart.vue` / `useBeefSetContributionChartOption.ts`。
- **依赖**：T02。
- **内容**：新图渲染、模式切换（share/amount）、loading/empty、ECharts init/resize/dispose、懒加载挂载于套利图正下方新 section。
- **验收**：
  1. 浏览器：套利图下出现「件套价值构成图 - 八件套」区块，默认占比模式 Y 轴 0-100%。
  2. 联动：套利图切件套规格/改权重/改筛选，构成图**同步**刷新，且不新增网络请求。
  3. 绝对金额模式下堆叠顶面 = 件套成品价折线（±0.01，重合属预期）。
  4. 代码规约：**不**对 contributionData/chartData 深 watch（只 watch chartOption 或浅引用）；无裸 `any`。
  5. `pnpm type-check` / `pnpm lint` / 相关 vitest 全绿。

### T04 可视化增强：完整度标注 + legend 归一化 + 放大/CSV（P1，可砍）

- **文件**：修改 `BeefSetContributionChart.vue` / `useBeefSetContributionChartOption.ts`（+ 相应测试更新）。
- **依赖**：T03。
- **内容**：浮动面板「数据完整度 XX%」+ `isSynthFilled` 区间淡色 `markArea` 遮罩；legend 隐藏系列后占比模式「按可见系列归一化」（重算 share 分子/分母为可见集）；放大弹窗与 CSV（CSV 需含 k 列，参照现有 `downloadModalCSV` 风格）。
- **验收**：完整度 = 非填充点数 / 总点数且遮罩区间与填充日一一对应；legend 隐藏后占比模式各行合计恢复 100%；CSV 头含日期/每部位/k。
- **砍项条件**：若排期紧，本任务整体可砍，不影响 P0 主链。

### T05 集成收口与回归门禁（P0）

- **文件**：视回归结果修改 `useBeefSetArbitrage.ts` / `BeefSetContributionChart.vue` / `ImportedBeefTab.vue` / option composable（问题修复）；无则不改任何文件、仅执行门禁与清单。
- **依赖**：T03（若 T04 做则 T04 后）。
- **内容**：全量门禁（`pnpm type-check`、`pnpm lint`、`pnpm test` 相关套件）+ 浏览器手工清单（含：套利图 CSV/表格列不受污染、两图日期 1:1、断档日空开、前向填充角标仍正常、整 tab 导出 png/pdf 含新图）。
- **验收**：门禁全绿；清单逐项通过；diff 中 `BeefSetArbitrageChart.vue` 与 `useBeefSetArbitrageChartOption.ts` 为**零改动**。

---

## 7. 依赖包列表

**预期零新增**：

- `vue@^3.5.21`：既有框架（`effectScope`/`computed`/`ref` 等均来自 vue）
- `echarts@^6.0.0`：既有
- `element-plus@^2.14.3`：既有（ElRadioGroup/ElSkeleton/ElTable 等）
- `dayjs@^1.11.19`：既有（日期范围默认值）
- `vitest@^2.0.0` + `happy-dom` + `@vue/test-utils`：既有测试链

无需 `npm/pnpm install` 任何新包。理由：状态共享走模块单例（非第三方库），图表沿用 ECharts，UI 沿用 Element Plus。

---

## 8. 共享知识（跨文件约定）

1. **API/类型**：新图数据一律走 `useBeefSetArbitrage()` 单例返回的 `contributionData`/`setConfigs`/`activeSetId`/`loading`；不新增任何 fetch 调用、不在子组件内 watch cpiStore 触发加载。
2. **`deep:true` watch 红线**：**禁止**对 `chartData`/`contributionData` 数组项深 watch。套利图现有 `deep:true`（`BeefSetArbitrageChart.vue:497-505`）是存量、不可向其中数组项加字段。新图只 watch `chartOption`（computed 身份变化）或浅依赖。
3. **裸 `any` 禁止**（ADR-003 已升 error）：需要时用行尾 `// eslint-disable-line @typescript-eslint/no-explicit-any -- <动态边界分类理由>`（本仓库 Wave6 教训：`disable-next-line` 会被 prettier 重排，动态边界优先行尾 disable 并附理由）。
4. **新文件行尾 LF**；遵循 prettier/stylelint 已配规则；不引入 provide/inject、不新增全局 store。
5. **单位**：全链路 元/公斤（除以 1000）；`partContribs/setPriceRaw/synthTotalRaw/k` 用**未 toFixed 的原始精度**计算，展示层再 toFixed —— 避免舍入误差污染占比/对齐。
6. **日期对齐**：`chartData` 与 `contributionData` 来自同一 `dailySeries`，索引/日期 1:1；改动任何一边需保证另一边同步，禁止各自维护独立日期集合。
7. **颜色/顺序**：系列按 `activeSetId` 当前 config 的 `parts` 权重降序；颜色取 `beef/chartColors.ts` 的 `CHART_COLORS` 同序。若未来支持自定义部位名需稳定配色，另行扩展（P2）。
8. **命名**：新文件/导出遵循现有 kebab-Pascal 组件名、`use*` composable 名；类型放数据源模块导出，不新建散落 d.ts。

---

## 9. 待明确事项（仅真正需要用户/PM 拍板的；其余已定案）

| # | 事项 | 定案/待定 |
| --- | --- | --- |
| Q-a | 构成图区块标题文案（「件套价值构成图 - 八件套」是否可接受） | 待用户认可；可改文案不影响结构 |
| Q-b | P1 增强（T04：完整度标注、legend 归一化、放大/CSV）本次是否纳入 | 待用户排期；缺省 = 本次只做 P0 主链 |
| — | 缩放口径 = 逐点对齐 k_t、占比为主视图、套利图零改动、时间粒度日频 | **已定案**（采纳 D1-D6，不再回抛） |
| — | 缺失日语义（整日丢弃 + 有价保留 null 断点）、新图放套利图正下方独立区块、类型放 `useBeefSetArbitrage.ts` 导出、颜色复用 `chartColors.ts` | **已定案** |
| — | 模块 `_shared` 单例生命周期假设：两个消费者组件同挂 `ImportedBeefTab`、同生同灭 | **已定案**（架构假设；若未来消费方生命周期解耦需重新评估持久化 watch 注册策略） |

---

_本文档为规划产出，不含实现代码。全部代码引用均标注文件与行号，可直接对照核查。_
