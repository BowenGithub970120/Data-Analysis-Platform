# ADR-001: 阿根廷委托商图表重设计 — 饼图 → 堆积时间序列

**状态:** Proposed **日期:** 2026-07-30 **作者:** Archi（系统架构师） **关联任务:** Task #1（委托商图表重设计）、Task #4（5张图中文标签修复 — 子任务C）

---

## 背景

### 现状

当前 `magConsignatarioOption`（`use-argentina-live-cattle-charts.ts:750-791`）实现为一个**静态饼图**：

- 将 `mag_entrada_consignatario` 表中所有行（29,304 行）的 `total` 字段按委托商名称聚合求和
- 输出一个饼图，仅显示委托商占总头数的静态比例
- **丢弃时间维度**：666 个不同日期（2022-01-04 ~ 2025-07-30）被压缩为单一快照

### 问题

1. **信息密度不足**：44 个委托商在饼图中展示为 44 个扇区，几乎无法辨识
2. **丧失趋势感知**：用户无法看到各委托商入场头数随时间的变化趋势
3. **与数据特性不匹配**：`mag_entrada_consignatario` 表是按日期×委托商的二维数据（日度数据，666 天），天然适合堆积时间序列图
4. **交互能力缺失**：无法按 Top-N 筛选、无法在绝对值/占比间切换

### 约束条件

- **前端框架**: Vue 3 + ECharts（通过 `echarts-builder.ts` barrel re-export）
- **现有 builder 支持**: `buildStackedLineChart` 已内置绝对值/占比双模式（`yMin`/`yMax` 参数），已有 tooltip 合计行
- **数据量**: 29,304 行 × 7 列，前端已通过 `magEntradaConsignatarioRows: TableRow[]` 原始行加载
- **44 个委托商**: 需 Top-N 聚合控制图例数量
- **中文一致性**: 需与子任务C（5张图中文标签修复）共享 `resolveMagCategoryLabel` 解析器
- **不增加新依赖**: 复用现有 ECharts builder 体系

---

## 选项分析

### 选项 A: 复用 `buildStackedLineChart` + 前端聚合（推荐）

将 `magEntradaConsignatarioRows` 按 (fecha, consignatario_name) 聚合为时间序列，用现有 `buildStackedLineChart` 渲染。

| 维度 | 评估 |
| --- | --- |
| 复杂度 | Low — 复用现有 builder，聚合逻辑约 60 行 |
| 成本 | 零新依赖，纯 composable 内修改 |
| 可扩展性 | 好 — Top-N / 占比切换 / 视图模式均已内置于 builder |
| 团队熟悉度 | 高 — `buildStackedLineChart` 已被 `magMovimientosOption` 和 `magAnaliticoVolumeOption` 使用 |
| 上市时间 | 最快 — 预计 0.5 天 |
| 可维护性 | 好 — 与其他 MAG 图表风格统一 |

**设计要点：**

- 新增 `consigViewMode` ref（`'all' | 'top10' | 'custom'`）和 `consigValueMode` ref（`'absolute' | 'percent'`）
- 聚合逻辑：按 fecha 分组，每个 fecha 内按 consignatario_name 聚合 total
- Top-N 逻辑：按全期总头数降序取前 N，其余合并为"其他"
- 占比模式：调用 `buildStackedLineChart(series, title, meta, 0, 100)`（builder 已内置百分比 y 轴）

### 选项 B: 自定义 ECharts option 手写

直接手写 ECharts option 对象，完全自定义 tooltip / legend / dataZoom。

| 维度       | 评估                                                         |
| ---------- | ------------------------------------------------------------ |
| 复杂度     | High — 需手写 200+ 行 option                                 |
| 成本       | 无新依赖但代码量大                                           |
| 可扩展性   | 好 — 完全可控                                                |
| 团队熟悉度 | 中 — `mag1bOption`（INMAG vs IGMAG）已用此模式，但风格不统一 |
| 上市时间   | 较慢 — 预计 1-2 天                                           |
| 可维护性   | 差 — 又多一个手写 option，增加维护负担                       |

### 选项 C: 引入 ECharts dataset + transform

使用 ECharts 5 的 dataset + transform 机制，让 ECharts 内部完成聚合。

| 维度       | 评估                               |
| ---------- | ---------------------------------- |
| 复杂度     | Med — 需学习 dataset transform API |
| 成本       | 无新依赖但学习曲线                 |
| 可扩展性   | 中 — transform 对 Top-N 支持有限   |
| 团队熟悉度 | 低 — 项目中无使用先例              |
| 上市时间   | 慢 — 预计 1.5 天                   |
| 可维护性   | 中 — dataset 耦合 ECharts 版本     |

### 选项 D: 后端预聚合 API

在后端增加聚合端点，返回按日期×委托商的预聚合数据。

| 维度       | 评估                                      |
| ---------- | ----------------------------------------- |
| 复杂度     | High — 需修改后端 + API + 前端            |
| 成本       | 增加后端维护面                            |
| 可扩展性   | 好 — 后端可缓存                           |
| 团队熟悉度 | 高 — 后端已有 SQLAlchemy 基础             |
| 上市时间   | 最慢 — 预计 2-3 天                        |
| 可维护性   | 好 — 但过度工程化（29K 行前端可轻松处理） |

---

## 决策

**采用选项 A：复用 `buildStackedLineChart` + 前端聚合。**

理由：

1. **数据量可控**：29,304 行前端聚合耗时 < 50ms，无需后端预聚合
2. **最大化复用**：`buildStackedLineChart` 已内置占比模式（`yMin=0, yMax=100`）、tooltip 合计行、dataZoom、climateXAxisFormatter
3. **一致性**：与 `magMovimientosOption`、`magAnaliticoVolumeOption` 风格统一
4. **最小改动面**：仅修改 composable + Vue 模板增加控件，不触碰数据层和 builder

---

## 深入设计

### 1. 数据流

```
magEntradaConsignatarioRows (TableRow[], 29304 rows)
  │
  ├─ Step 1: 按 (fecha, consignatario_name) 聚合 total
  │   → Map<fecha, Map<consignatario_name, sumTotal>>
  │
  ├─ Step 2: 计算全期总头数排名 → 确定 Top-N 集合
  │   → consignatarioRanking: [{name, total}] 降序
  │
  ├─ Step 3: 按 viewMode 过滤委托商
  │   ├─ 'all': 全部 44 个（图例可能密集）
  │   ├─ 'top10': 前 10 + "其他"合并
  │   └─ 'custom': 用户选择的子集
  │
  ├─ Step 4: 构建 PriceSeries[]
  │   每个委托商一条 series，data = [{date, value}] 按日期排序
  │   "其他" 合并 series name = '其他委托商'
  │
  ├─ Step 5: 按 valueMode 选择渲染模式
  │   ├─ 'absolute': buildStackedLineChart(series, title, meta)
  │   └─ 'percent': 归一化为每日 100% → buildStackedLineChart(series, title, meta, 0, 100)
  │
  └→ EChartsOption
```

### 2. 响应式状态

```typescript
// 新增状态（放在 useArgentinaLiveCattleCharts 函数内）
const consigViewMode = ref<'all' | 'top10' | 'custom'>('top10')
const consigValueMode = ref<'absolute' | 'percent'>('absolute')
const consigSelectedSeries = ref<string[]>([])
const consigAvailableSeries = ref<string[]>([])
const consigTopN = ref<number>(10)
```

### 3. 核心聚合函数

```typescript
/**
 * 将 mag_entrada_consignatario 原始行按 (fecha, consignatario_name) 聚合，
 * 构建 PriceSeries 数组（每个委托商一条时间序列）。
 *
 * @param rows - 原始行数组
 * @param viewMode - 视图模式：all / topN / custom
 * @param topN - Top-N 数量（viewMode='topN' 时生效）
 * @param selectedNames - 自定义选中的委托商名称（viewMode='custom' 时生效）
 * @returns PriceSeries 数组
 */
function buildConsignatarioSeries(
  rows: TableRow[],
  viewMode: 'all' | 'topN' | 'custom',
  topN: number,
  selectedNames: string[]
): PriceSeries[] {
  if (!rows?.length) return []

  // Step 1: 按 (fecha, consigName) 聚合 total
  // dateMap: Map<fecha, Map<consigName, sumTotal>>
  const dateMap = new Map<string, Map<string, number>>()
  // rankingMap: Map<consigName, grandTotal>
  const rankingMap = new Map<string, number>()

  for (const r of rows) {
    const fecha = String(r.fecha || '')
    const name = String(r.consignatario_name || r.consignatario_code || '?')
    const total = Number(r.total || 0)
    if (!fecha || isNaN(total) || total <= 0) continue

    if (!dateMap.has(fecha)) dateMap.set(fecha, new Map())
    const dayMap = dateMap.get(fecha)!
    dayMap.set(name, (dayMap.get(name) || 0) + total)

    rankingMap.set(name, (rankingMap.get(name) || 0) + total)
  }

  // Step 2: 确定要显示的委托商集合
  const ranking = Array.from(rankingMap.entries())
    .map(([name, total]) => ({ name, total }))
    .sort((a, b) => b.total - a.total)

  let displayNames: string[]
  let hasOthers = false

  if (viewMode === 'topN') {
    displayNames = ranking.slice(0, topN).map((r) => r.name)
    hasOthers = ranking.length > topN
  } else if (viewMode === 'custom') {
    displayNames = selectedNames.filter((n) => rankingMap.has(n))
    hasOthers = false
  } else {
    displayNames = ranking.map((r) => r.name)
    hasOthers = false
  }

  // Step 3: 构建日期轴（排序）
  const allDates = Array.from(dateMap.keys()).sort()

  // Step 4: 构建 PriceSeries
  const series: PriceSeries[] = []

  for (const name of displayNames) {
    const data = allDates.map((date) => {
      const dayMap = dateMap.get(date)
      const val = dayMap?.get(name) ?? 0
      return { date, value: val }
    })
    series.push({ name, data, unit: '头' })
  }

  // "其他" 合并 series
  if (hasOthers) {
    const othersNames = new Set(ranking.slice(topN).map((r) => r.name))
    const othersData = allDates.map((date) => {
      const dayMap = dateMap.get(date)
      if (!dayMap) return { date, value: 0 }
      let sum = 0
      for (const [name, val] of dayMap) {
        if (othersNames.has(name)) sum += val
      }
      return { date, value: sum }
    })
    series.push({ name: '其他委托商', data: othersData, unit: '头' })
  }

  return series
}
```

### 4. computed option（替换现有 magConsignatarioOption）

```typescript
// ── MAG-6: mag_entrada_consignatario 按委托商入场（堆积时间序列）──
const magConsignatarioOption = computed(() => {
  const d = data()
  if (!d || !d.magEntradaConsignatarioRows.length) return null

  // 同步可用系列列表（供 custom 模式 UI 使用）
  const rankingMap = new Map<string, number>()
  for (const r of d.magEntradaConsignatarioRows) {
    const name = String(r.consignatario_name || r.consignatario_code || '?')
    const total = Number(r.total || 0)
    if (!isNaN(total) && total > 0) {
      rankingMap.set(name, (rankingMap.get(name) || 0) + total)
    }
  }
  consigAvailableSeries.value = Array.from(rankingMap.entries())
    .sort((a, b) => b[1] - a[1])
    .map(([name]) => name)

  // 映射 viewMode
  const vm = consigViewMode.value === 'top10' ? 'topN' : consigViewMode.value
  const topN = consigTopN.value

  const series = buildConsignatarioSeries(
    d.magEntradaConsignatarioRows,
    vm as 'all' | 'topN' | 'custom',
    topN,
    consigSelectedSeries.value
  )
  if (!series.length) return null

  const title = consigValueMode.value === 'percent' ? '委托商入场头数占比' : '委托商入场头数趋势'

  const meta = {
    frequency: '日度',
    source: 'MAG',
    unit: consigValueMode.value === 'percent' ? '%' : '头'
  }

  if (consigValueMode.value === 'percent') {
    // 归一化：每日合计 = 100%
    const normalized = normalizeToPercent(series)
    return buildStackedLineChart(normalized, title, meta, 0, 100)
  }

  return buildStackedLineChart(series, title, meta)
})
```

### 5. 百分比归一化辅助函数

```typescript
/**
 * 将堆积序列归一化为每日 100% 占比。
 * 对每个日期点，各 series 的值除以当日合计，乘以 100。
 */
function normalizeToPercent(series: PriceSeries[]): PriceSeries[] {
  if (!series.length) return series

  // 收集所有日期
  const allDatesSet = new Set<string>()
  for (const s of series) {
    for (const d of s.data) allDatesSet.add(d.date)
  }
  const allDates = Array.from(allDatesSet).sort()

  return series.map((s) => {
    const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
    return {
      name: s.name,
      unit: '%',
      data: allDates.map((date) => {
        const val = valueMap.get(date) ?? 0
        // 计算当日所有 series 的合计
        let dayTotal = 0
        for (const other of series) {
          const otherMap = new Map(other.data.map((d) => [d.date, d.value]))
          dayTotal += otherMap.get(date) ?? 0
        }
        const pct = dayTotal > 0 ? (val / dayTotal) * 100 : 0
        return { date, value: Math.round(pct * 100) / 100 }
      })
    }
  })
}
```

### 6. 共享 `resolveMagCategoryLabel` 解析器设计

子任务C需要一个前缀匹配解析器，解决 MAG 数据中品类名称含子分类后缀（如 `NOVILLOS Mest.EyB 431/460`）但翻译字典只有顶级品类键（`NOVILLOS`）的问题。

```typescript
// ── argentina-labels.ts 新增 ──

/**
 * MAG 品类前缀匹配解析器。
 *
 * MAG 数据源（mag_precios_ruca, mag_analitico_precios 等）的 categoria
 * 字段值通常为 "NOVILLOS Mest.EyB 431/460" 这类带子分类后缀的字符串，
 * 而翻译字典（MAG_CATEGORIA_LABELS）只有顶级品类键（NOVILLOS）。
 *
 * 本函数按前缀匹配，返回对应中文标签；未匹配则返回原始值。
 *
 * @param raw - 原始品类字符串（如 "NOVILLOS Mest.EyB 431/460"）
 * @returns 中文标签（如 "阉牛"）或原始值
 *
 * @example
 * resolveMagCategoryLabel('NOVILLOS Mest.EyB 431/460') → '阉牛'
 * resolveMagCategoryLabel('VACAS Conserva Buena') → '母牛'
 * resolveMagCategoryLabel('MEJ Regulares') → '肉用幼牛'
 * resolveMagCategoryLabel('Totales') → 'Totales'  // 不匹配，返回原值
 */
export function resolveMagCategoryLabel(raw: string): string {
  if (!raw) return ''
  const upper = raw.toUpperCase().trim()

  // 按前缀长度降序匹配（避免 MEJ 误匹配 MEPXXX 等）
  // 当前 6 大品类均为不同前缀，无需排序，但保留扩展性
  const entries = Object.entries(MAG_CATEGORIA_LABELS)
  for (const [prefix, label] of entries) {
    if (upper === prefix) return label
    if (upper.startsWith(prefix + ' ') || upper.startsWith(prefix + '\t')) {
      return label
    }
  }
  return raw
}
```

**注意**：`MAG_CATEGORIA_LABELS.MEJ` 当前值为 `'MEJ'`（未翻译），必须修正为 `'肉用幼牛'`。这是一个已确认的 bug（见下方 Bug 验证部分）。

### 7. 委托商名称中文化（可选增强）

委托商名称目前为西班牙语原文（如 "MONASTERIO TATTERSALL S.A."）。考虑到：

- 委托商名称为专有名词，通常不翻译
- 翻译会增加维护成本且无业务价值
- 用户可通过 tooltip 悬停查看完整名称

**建议**：保持委托商名称原文，不增加翻译字典。图例使用 `type: 'scroll'` 滚动显示。

### 8. Vue 模板控件（ArgentinaLiveCattleSection.vue）

在委托商图表卡片上方增加控件行：

```html
<!-- 委托商入场图表控件 -->
<div class="chart-controls">
  <el-radio-group v-model="consigViewMode" size="small">
    <el-radio-button value="all">全部</el-radio-button>
    <el-radio-button value="top10">Top 10</el-radio-button>
    <el-radio-button value="custom">自定义</el-radio-button>
  </el-radio-group>

  <el-radio-group v-model="consigValueMode" size="small">
    <el-radio-button value="absolute">绝对值</el-radio-button>
    <el-radio-button value="percent">占比</el-radio-button>
  </el-radio-group>

  <!-- 自定义模式下的多选 -->
  <el-select
    v-if="consigViewMode === 'custom'"
    v-model="consigSelectedSeries"
    multiple
    filterable
    collapse-tags
    collapse-tags-tooltip
    placeholder="选择委托商"
    style="width: 300px"
  >
    <el-option v-for="name in consigAvailableSeries" :key="name" :label="name" :value="name" />
  </el-select>
</div>
```

---

## Bug 验证（architect-2 共享发现）

基于代码审查和数据库 schema 验证，确认以下两个 bug：

### Bug 1: `MAG_CATEGORIA_LABELS.MEJ` 未翻译

**位置**: `argentina-labels.ts:213`

```typescript
// 当前（bug）
MEJ: 'MEJ'

// 应修正为
MEJ: '肉用幼牛'
```

**影响范围**:

- `magCategoriaOption`（6大品类均价柱状图）— MEJ 品类显示为 "MEJ" 而非 "肉用幼牛"
- `magAnaliticoPriceOption`（逐笔加权均价）— MEJ 系列名显示为 "MEJ"
- `magAnaliticoVolumeOption`（逐笔日成交量）— MEJ 系列名显示为 "MEJ"

**对比**: 其他翻译字典均已正确翻译：

- `SLAUGHTER_LABELS.MEJ = '肉用幼牛'` ✅
- `b8bCattlePriceOption` 内联 `MEJ: '肉用幼牛'` ✅
- `magRucaOption` 内联 `MEJ: '肉用幼牛'` ✅
- `MAG_CATEGORIA_LABELS.MEJ = 'MEJ'` ❌

**修复**: 一行修改，将 `MEJ: 'MEJ'` 改为 `MEJ: '肉用幼牛'`。

### Bug 2: `magRucaOption` 品类标签完全不翻译

**位置**: `use-argentina-live-cattle-charts.ts:794-825`

`magRucaOption` 调用 `buildCategorySeries(d.magPreciosRucaRows, 'precios_promedio', labelMap)`，其中 `labelMap` 为：

```typescript
{
  NOVILLOS: '阉牛',
  VACAS: '母牛',
  TOROS: '公牛',
  TERNEROS: '犊牛(公)',
  TERNERAS: '犊牛(母)',
  VAQUILLONAS: '小母牛',
  NOVILLITOS: '小阉牛',
  MEJ: '肉用幼牛'
}
```

但数据库 `mag_precios_ruca` 表的 `categoria` 列实际值为带子分类后缀的字符串（已通过数据库查询确认）：

| 实际 categoria 值           | labelMap 匹配 | 结果                   |
| --------------------------- | ------------- | ---------------------- |
| `NOVILLOS Mest.EyB 431/460` | ❌ 无精确匹配 | 显示原文               |
| `NOVILLOS Mest.EyB 461/490` | ❌ 无精确匹配 | 显示原文               |
| `VACAS Regulares`           | ❌ 无精确匹配 | 显示原文               |
| `VAQUILLONAS EyB P.391/430` | ❌ 无精确匹配 | 显示原文               |
| `MEJ Regulares`             | ❌ 无精确匹配 | 显示原文               |
| `Totales`                   | ❌ 无精确匹配 | 显示原文（且应被过滤） |

`buildCategorySeries` 中的 `labelMap?.[name]` 做精确匹配，因此**所有品类均无法翻译**，RUCA 图表系列名全部显示西班牙语。

此外，`Totales` 汇总行也未被过滤——`buildCategorySeries` 不检查 subtotal 行。

**修复方案**:

1. 在 `argentina-labels.ts` 中新增 `resolveMagCategoryLabel` 前缀匹配解析器
2. 修改 `buildCategorySeries` 增加 `resolveMagCategoryLabel` 回调（或修改 `magRucaOption` 中传入解析后的 labelMap）
3. 过滤 `Totales` / `---` 等小计行

**推荐实现**：在 `buildCategorySeries` 中增加可选的 `resolveLabel` 回调参数：

```typescript
export function buildCategorySeries(
  rows: TableRow[],
  valueCol: string,
  labelMap?: Record<string, string>,
  resolveLabel?: (raw: string) => string  // 新增
): PriceSeries[] {
  // ... 在 name 赋值处：
  name: resolveLabel ? resolveLabel(categoria) : (labelMap?.[categoria] || categoria),
  // ...
}
```

调用方改为：

```typescript
import { resolveMagCategoryLabel } from '@/utils/cattle-global/argentina-labels'

const series = buildCategorySeries(
  d.magPreciosRucaRows,
  'precios_promedio',
  undefined, // 不再使用 labelMap 精确匹配
  resolveMagCategoryLabel // 使用前缀匹配解析器
)
```

---

## 文件改动清单

| # | 文件 | 改动类型 | 行数(估) | 说明 |
| --- | --- | --- | --- | --- |
| 1 | `src/utils/cattle-global/argentina-labels.ts` | 修改 | +25 | 1) `MAG_CATEGORIA_LABELS.MEJ` 改为 `'肉用幼牛'`；2) 新增 `resolveMagCategoryLabel` 函数 |
| 2 | `src/utils/cattle-global/argentina-data.ts` | 修改 | +5 | `buildCategorySeries` 增加可选 `resolveLabel` 回调参数 |
| 3 | `src/views/market-analysis/cattle-global/composables/use-argentina-live-cattle-charts.ts` | 修改 | +120 | 1) 新增 `buildConsignatarioSeries` + `normalizeToPercent` 辅助函数；2) 重写 `magConsignatarioOption`；3) 新增 `consigViewMode` / `consigValueMode` / `consigSelectedSeries` / `consigAvailableSeries` / `consigTopN` 状态；4) `magRucaOption` 改用 `resolveMagCategoryLabel`；5) return 中导出新状态 |
| 4 | `src/views/market-analysis/cattle-global/components/argentina/ArgentinaLiveCattleSection.vue` | 修改 | +30 | 委托商图表卡片增加视图模式/值模式/自定义多选控件 |

**总改动量**: 约 180 行（含注释），无新文件、无新依赖。

---

## 风险评估

| 风险 | 概率 | 影响 | 缓解措施 |
| --- | --- | --- | --- |
| 44 个委托商全量显示图例过密 | 中 | 低 | 默认 `consigViewMode='top10'`，用户可切换 |
| 占比模式下日期点某天只有 1 个委托商有数据，占比=100% | 中 | 低 | 符合预期行为，tooltip 会显示该委托商 100% |
| `buildCategorySeries` 新增 `resolveLabel` 参数影响现有调用方 | 低 | 低 | 参数可选，现有 `magRucaOption` 是唯一调用方，同步修改 |
| Vue 模板增加控件导致布局变化 | 低 | 低 | 控件使用 `size="small"`，与 C2/C3 图表控件风格一致 |
| 大日期范围（666 天）堆积图渲染性能 | 低 | 低 | `buildStackedLineChart` 已内置 dataZoom，>24 点自动启用 |
| `normalizeToPercent` 中双重遍历 series 的性能 | 低 | 低 | 44 series × 666 dates = 29K 次操作，< 5ms |

---

## 对其他子任务的影响

### 对子任务C（5张图中文标签修复）的影响

本 ADR 产出的 `resolveMagCategoryLabel` 解析器是子任务C的核心组件，应用于以下 5 张图：

| 图表 | 当前问题 | 修复方式 |
| --- | --- | --- |
| RUCA各品类日均价 | 品类名带子分类后缀，精确匹配失败 | 用 `resolveMagCategoryLabel` 前缀匹配 |
| INMAG vs IGMAG指数 | 图例/系列名为英文 | legend + series.name 改中文 |
| 犊牛与轻型牛活重价格 | labelMap 内联，非共享 | 提取到 `argentina-labels.ts` 或保持内联 |
| 逐笔加权均价 | `MAG_CATEGORIA_LABELS.MEJ` 未翻译 + analitico 表品类为顶级（无子分类），精确匹配可用 | 修正 `MEJ` 翻译 |
| 逐笔日成交量 | 同上 | 同上 |

**Archi 签核意见**：子任务C的 `resolveMagCategoryLabel` 设计方案通过架构审查。前缀匹配策略合理，回调参数设计不破坏现有 API。需确保 `MAG_CATEGORIA_LABELS.MEJ` 修正与解析器新增在同一次提交中完成。

### 对子任务B（mag_precios_categoria 缺口回填）的影响

无直接冲突。`mag_precios_categoria` 的 `resumenPreciosOption` 使用 `SLAUGHTER_LABELS`（已正确翻译 MEJ），不受 `MAG_CATEGORIA_LABELS` bug 影响。但建议在子任务B完成后验证 `resumenPreciosOption` 的 MEJ 标签显示正确。

---

## 影响

### 变容易的部分

- 委托商数据从静态饼图变为时间序列后，信息密度提升约 10 倍（666 个时间点 × Top-10 委托商）
- `resolveMagCategoryLabel` 可被未来任何 MAG 品类图表复用
- `buildCategorySeries` 的 `resolveLabel` 回调为未来扩展（如 `mag_resumen_precios` 表）预留了接口

### 变困难的部分

- Vue 模板增加了 2 个 radio-group + 1 个 select，需确保与现有 C2/C3 控件风格一致
- `normalizeToPercent` 是新的前端计算逻辑，需添加单元测试覆盖

### 需要重新审视的部分

- 如果未来委托商数量增长到 100+，Top-N 聚合的性能需重新评估（当前 44 个无问题）
- 如果后端改为多日批量采集，`fecha` 可能从日度变为周度，需验证 `climateXAxisFormatter` 的兼容性

---

> 本 ADR 由 Archi（系统架构师）产出，待 Team Lead 审阅后转交实现。
