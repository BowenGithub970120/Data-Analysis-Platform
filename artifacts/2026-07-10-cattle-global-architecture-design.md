# cattle-global 菜单 Tab 架构统一设计

> 日期: 2026-07-10 | 版本: v1.0 | 状态: 待用户审阅

## 一、问题陈述

`/market-analysis/cattle-global` 菜单下 4 个 Dashboard 组件（Brazil/Argentina/Country/Climate）虽然布局相似，但实现细节散乱：

| 维度 | 现状 | 目标 |
| --- | --- | --- |
| 数据加载归属 | 3 个自加载 + 1 个父级加载 | **全部上提到 index.vue + store 统一管理** |
| 空/错态组件 | `_shared/EmptyState` + `el-empty` + `el-empty+button` 三套 | **统一使用 `BaseDashboard` 壳** |
| 链段配置 | 4 个 dashboard 模板里硬编码 `<ChainSection>` | **集中到 `CHAIN_SECTIONS` 常量** |
| Climate 速查卡 | 硬编码在 ClimateDashboard 模板里 | **通过 `#impact` 可选插槽** |
| Brazil B3 默认月 | 内部 `downstreamRef` + 模板特例 | **通过 `#section-{key}` 插槽覆盖** |
| 折叠状态 | 3 处独立维护（dashboard/SubTabContent/ClimateDashboard） | **由 `BaseDashboard` 统一管理** |
| `hasAnyChart` 检查 | 3 套不同字段集合 | **统一用 `data` 存在性 + `sections.showFn` 决定** |
| CSS 样式 | 4 套近乎重复 | **1 套 `BaseDashboard` 样式** |
| 错误重试 | 各 dashboard 各自实现 | **BaseDashboard 触发 `@retry`，index.vue 调用 store** |
| 缓存策略 | 切换 Tab 重新加载 | **读 store 缓存**（已访问过的 Tab 不重载） |

## 二、目标

1. **统一 4 个 dashboard 的结构** — 全部通过 `BaseDashboard` 壳渲染
2. **集中化链段配置** — 新增/调整链段只改 1 个常量
3. **数据加载上提** — index.vue 统一调度，store 统一缓存
4. **保持视觉一致** — 改动前后显示像素级一致
5. **支持扩展** — 加新国家 / 新专题 Tab / 新链段，模板代码 ≤ 30 行

## 三、架构设计

### 3.1 整体分层

```
┌─────────────────────────────────────────────────────────┐
│  index.vue (入口层)                                      │
│  - 维护 activeTab / dateRange / lastUpdated             │
│  - 调度 store.loadTabData(tab)                          │
│  - 渲染 <DashboardForTab :tab="activeTab" />            │
└──────────────────────┬──────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────┐
│  DashboardForTab.vue (路由层 — 9 个 tab 选 1)            │
│  - 根据 tab 选 BRAZIL_DASHBOARD / ARGENTINA_DASHBOARD    │
│    / COUNTRY_DASHBOARD / CLIMATE_DASHBOARD              │
│  - 4 个薄壳 ≈ 30 行/个                                   │
└──────────────────────┬──────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────┐
│  *Dashboard.vue (实例层 — 4 个薄壳)                      │
│  - 声明本 dashboard 专属的 sections 列表                 │
│  - 声明 defaultOpen 文案                                 │
│  - 用 #impact / #section-{key} 处理特例                  │
└──────────────────────┬──────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────┐
│  BaseDashboard.vue (壳层 — 唯一通用 4 态)                │
│  - loading / error / empty / data 四态                   │
│  - 渲染 #impact 插槽（Climate 速查卡）                  │
│  - 渲染 <ChainSection v-for="section in visibleSections"│
│  - 触发 @retry 给父级                                    │
└──────────────────────┬──────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────┐
│  ChainSection.vue (链段容器 — 已存在, 不改)              │
│  - 标题 + 折叠状态                                       │
│  - 默认 slot 放 section component                        │
└──────────────────────┬──────────────────────────────────┘
                       ↓
                业务 section 组件 (CountryUpstreamSection 等 — 不改)
```

### 3.2 数据流

```
index.vue
  │
  ├─ watch(activeTab, dateRange) ──→ store.loadTabData(tab)
  │                                       │
  │                                       ↓
  │                              LOOKUP[tab](dateStart, dateEnd)
  │                                       │
  │                                       ↓
  │                              store.dashboardData[tab] = result
  │                              store.dashboardTimestamp[tab] = now
  │
  └─ <DashboardForTab :tab="activeTab" />
        │
        ├─ 内部使用 useCattleGlobalStore()
        ├─ 从 store 读取: data = store.dashboardData[tab]  (响应式)
        │                  loading = store.dashboardLoading[tab]
        │                  error = store.dashboardError[tab]
        ├─ 把 data / loading / error 传给 BaseDashboard
        └─ 监听 @retry → store.loadTabData(tab, { force: true })
```

### 3.3 新增文件

| 文件                                          | 角色                          | 估计行数 |
| --------------------------------------------- | ----------------------------- | -------- |
| `components/dashboard/BaseDashboard.vue`      | 4 态壳 + 链段渲染             | ~150     |
| `components/dashboard/dashboard-loaders.ts`   | 9 个 tab 的 loader 注册表     | ~40      |
| `components/dashboard/chain-sections.ts`      | CHAIN_SECTIONS 常量集中定义   | ~80      |
| `components/dashboard/DashboardForTab.vue`    | 路由层: 根据 tab 选 dashboard | ~30      |
| `components/dashboard/BrazilDashboard.vue`    | Brazil 薄壳 (替换)            | ~40      |
| `components/dashboard/ArgentinaDashboard.vue` | Argentina 薄壳 (替换)         | ~40      |
| `components/dashboard/CountryDashboard.vue`   | Country 薄壳 (替换)           | ~40      |
| `components/dashboard/ClimateDashboard.vue`   | Climate 薄壳 (替换)           | ~50      |

### 3.4 修改文件

| 文件 | 修改 |
| --- | --- |
| `index.vue` | 删除 4 个 `defineAsyncComponent` + 自加载逻辑；改用 `<DashboardForTab>` + `store.loadTabData` |
| `store/modules/cattle-global.ts` | 加 `dashboardData/Loading/Error/Timestamp` + `loadTabData(tab, opts?)` action |

## 四、关键设计决策

### 4.1 缓存策略

- `loadTabData(tab, { force?: boolean })`
  - 若 `data[tab]` 已存在 + 不强制 → 直接返回（避免重切 Tab 重载）
  - 若 `data[tab]` 不存在 → 异步加载
  - 加载期间 `loading[tab] = true`，完成后置 `data[tab]`
  - 失败时 `error[tab] = message`
- `dateRange` 变化时 → 强制刷新当前 active tab
- 用户手动点"刷新"按钮 → `{ force: true }` 重载

### 4.2 Section 插槽语义

- BaseDashboard 默认渲染：`<component :is="section.component" v-bind="section.props(data)" />`
- 调用方可用 `#section-{key}` 插槽覆盖，例如 Brazil：
  ```vue
  <BaseDashboard ...>
    <template #section-downstream="{ data }">
      <BrazilDownstream
        ref="downstreamRef"
        :data="data"
        :open="brazilChainOpen.downstream"
        @update:open="(v) => (brazilChainOpen.downstream = v)"
      />
    </template>
  </BaseDashboard>
  ```
- 插槽 slot props 暴露 `{ data, section }` 方便调用方访问配置

### 4.3 折叠状态归属

- 由 `BaseDashboard` 内部维护 `openState: Record<string, boolean>`
- 初始化为各 section 的 `defaultOpen`
- 调用方如需外部控制 → 通过 `v-model:open` prop 传入（与 ChainSection 一致）
- Brazil `downstreamRef` 模式：插槽可以同时控制 `open` 状态 + 接收 `v-model:open`

### 4.4 错误重试

- BaseDashboard 渲染 `<EmptyState type="error" @action="emit('retry')" />`
- DashboardForTab 监听 `@retry` → `store.loadTabData(tab, { force: true })`
- 这样 index.vue 不需要知道 dashboard 内部细节

### 4.5 chain-sections.ts 数据结构

```ts
type SectionPropsBuilder<TData> = (data: TData) => Record<string, any>

export interface ChainSectionConfig<TData = any> {
  key: string // 唯一标识
  title: string // 链段标题
  component: Component | (() => Promise<{ default: Component }>) // 支持异步
  defaultOpen: boolean // 默认展开/折叠
  showFn?: SectionPropsBuilder<TData> // (data) => boolean: 是否显示
  props?: SectionPropsBuilder<TData> // (data) => 传给 component 的 props
}

// ── 9 个 tab 各自的 sections ──

export const BRAZIL_CHAIN_SECTIONS: ChainSectionConfig[] = [
  {
    key: 'upstream',
    title: '上游 · 国际基准与贸易',
    component: BrazilUpstream,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'midstream',
    title: '中游 · 屠宰与生产',
    component: BrazilMidstream,
    defaultOpen: true,
    showFn: () => true
  }
  // downstream 走 #section-downstream 插槽
]

export const ARGENTINA_CHAIN_SECTIONS: ChainSectionConfig[] = [
  {
    key: 'upstream',
    title: '上游 · 国际基准与贸易',
    component: ArgentinaUpstream,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'midstream',
    title: '中游 · 屠宰、生产与行业综合',
    component: ArgentinaMidstream,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'downstream',
    title: '下游 · 国内价格',
    component: ArgentinaDownstream,
    defaultOpen: false,
    showFn: () => true
  }
]

export const COUNTRY_CHAIN_SECTIONS: ChainSectionConfig[] = [
  {
    key: 'keyMetric',
    title: '关键指标趋势',
    component: CountryKeyMetricTrend,
    defaultOpen: true,
    showFn: (d) => d.overview.kpis.some((k) => k.sparkline?.length >= 2)
  },
  {
    key: 'upstream',
    title: '上游 · 国际基准与贸易',
    component: CountryUpstreamSection,
    defaultOpen: true,
    showFn: (d) => hasUpstream(d)
  },
  {
    key: 'midstream',
    title: '中游 · 屠宰/产量/存栏',
    component: CountryMidstreamSection,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'downstream',
    title: '下游 · 价格与期货',
    component: CountryDownstreamSection,
    defaultOpen: true,
    showFn: (d) => hasDownstream(d)
  },
  {
    key: 'trade',
    title: '出口快照',
    component: CountryTradeSection,
    defaultOpen: true,
    showFn: (d) => hasTrade(d)
  }
]

export const CLIMATE_CHAIN_SECTIONS: ChainSectionConfig[] = [
  {
    key: 'enso',
    title: 'ENSO主信号',
    component: EnsoSection,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'amplifier',
    title: '放大/衰减',
    component: AmplifierSection,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'regional',
    title: '区域冲击',
    component: RegionalSection,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'background',
    title: '背景趋势',
    component: BackgroundSection,
    defaultOpen: true,
    showFn: () => true
  },
  {
    key: 'monitor',
    title: '高频监测',
    component: MonitorSection,
    defaultOpen: false,
    showFn: () => true
  }
]
```

### 4.6 dashboard-loaders.ts

```ts
import type { CountryId } from '@/types/cattle-global'
import { aggregateBrazilData } from '@/utils/cattle-global/country-aggregator'
import { loadArgentinaDataViaAggregator } from '@/utils/cattle-global/argentina-data'
import {
  aggregateCountryData,
  aggregateClimateData
} from '@/utils/cattle-global/country-aggregator'

type DashboardLoader<T = any> = (dateStart: string | null, dateEnd: string | null) => Promise<T>

export const DASHBOARD_LOADERS: Record<OuterTabName, DashboardLoader> = {
  brazil: aggregateBrazilData,
  argentina: loadArgentinaDataViaAggregator,
  uruguay: (s, e) => aggregateCountryData('uruguay', s, e),
  usa: (s, e) => aggregateCountryData('usa', s, e),
  canada: (s, e) => aggregateCountryData('canada', s, e),
  australia: (s, e) => aggregateCountryData('australia', s, e),
  new_zealand: (s, e) => aggregateCountryData('new_zealand', s, e),
  europe: (s, e) => aggregateCountryData('europe', s, e),
  climate: aggregateClimateData,
  global: async () => null // 已被删除
}
```

## 五、BaseDashboard.vue 接口

```vue
<template>
  <div class="cgv2-base-dashboard">
    <!-- 加载中 -->
    <div v-if="loading" class="cgv2-base-dashboard__skeleton">
      <ElSkeleton :rows="skeletonRows" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="cgv2-base-dashboard__error">
      <EmptyState
        type="error"
        :title="error"
        :description="errorDescription || '数据加载失败，请稍后重试'"
        action-text="重试"
        @action="emit('retry')"
      />
    </div>

    <!-- 空态 -->
    <div v-else-if="!data" class="cgv2-base-dashboard__empty">
      <EmptyState type="empty" :title="emptyTitle || '暂无数据'" :description="emptyDescription" />
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 可选 impact 插槽（Climate 速查卡） -->
      <slot name="impact" :data="data" />

      <!-- 链段 -->
      <ChainSection
        v-for="section in visibleSections"
        :key="section.key"
        :chain="section.key"
        :title="section.title"
        v-model:open="openState[section.key]"
      >
        <!-- 优先用插槽，否则用默认 component 渲染 -->
        <slot :name="`section-${section.key}`" :data="data" :section="section">
          <component :is="section.component" v-bind="getSectionProps(section, data)" />
        </slot>
      </ChainSection>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed, reactive, watch } from 'vue'
  import type { ChainSectionConfig } from './chain-sections'
  import ChainSection from '../charts/ChainSection.vue'
  import EmptyState from '../../_shared/EmptyState.vue'

  const props = withDefaults(
    defineProps<{
      data: any
      loading: boolean
      error: string | null
      sections: ChainSectionConfig[]
      skeletonRows?: number
      emptyTitle?: string
      emptyDescription?: string
      errorDescription?: string
    }>(),
    {
      skeletonRows: 6
    }
  )

  const emit = defineEmits<{
    retry: []
  }>()

  // ── 折叠状态 ──
  const openState = reactive<Record<string, boolean>>({})

  // 初始化 openState（仅一次）
  for (const section of props.sections) {
    openState[section.key] = section.defaultOpen
  }

  // 监听 sections 变化时同步（热替换场景）
  watch(
    () => props.sections.map((s) => s.key).join(','),
    () => {
      for (const section of props.sections) {
        if (!(section.key in openState)) {
          openState[section.key] = section.defaultOpen
        }
      }
    }
  )

  // ── 可见链段（按 showFn 过滤） ──
  const visibleSections = computed(() =>
    props.sections.filter((s) => !s.showFn || s.showFn(props.data))
  )

  // ── 默认 section props ──
  function getSectionProps(section: ChainSectionConfig, data: any) {
    if (section.props) return section.props(data)
    return { data, loading: false }
  }
</script>
```

## 六、Store 扩展

```ts
// store/modules/cattle-global.ts
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import type { OuterTabName } from '@/types/cattle-global'
import { DASHBOARD_LOADERS } from '@/views/market-analysis/cattle-global/components/dashboard/dashboard-loaders'

export const useCattleGlobalStore = defineStore(
  'cattleGlobal',
  () => {
    // ── 原有字段（保持兼容） ──
    const displayDateStart = ref<string | null>(null)
    const displayDateEnd = ref<string | null>(null)

    // ── 新增：每 tab 的数据状态 ──
    const dashboardData = reactive<Record<OuterTabName, any | null>>({
      brazil: null,
      argentina: null,
      uruguay: null,
      usa: null,
      canada: null,
      australia: null,
      new_zealand: null,
      europe: null,
      climate: null,
      global: null
    } as any)

    const dashboardLoading = reactive<Record<OuterTabName, boolean>>({} as any)
    const dashboardError = reactive<Record<OuterTabName, string | null>>({} as any)
    const dashboardTimestamp = reactive<Record<OuterTabName, string | null>>({} as any)

    async function loadTabData(tab: OuterTabName, opts: { force?: boolean } = {}) {
      if (!opts.force && dashboardData[tab] !== null) return // 命中缓存

      dashboardLoading[tab] = true
      dashboardError[tab] = null
      try {
        const loader = DASHBOARD_LOADERS[tab]
        if (!loader) throw new Error(`No loader for tab: ${tab}`)
        dashboardData[tab] = await loader(displayDateStart.value, displayDateEnd.value)
        dashboardTimestamp[tab] = new Date().toISOString()
      } catch (e: any) {
        dashboardError[tab] = e?.message || '数据加载失败'
        dashboardData[tab] = null
      } finally {
        dashboardLoading[tab] = false
      }
    }

    return {
      displayDateStart,
      displayDateEnd,
      dashboardData,
      dashboardLoading,
      dashboardError,
      dashboardTimestamp,
      loadTabData
    }
  },
  {
    persist: {
      pick: ['displayDateStart', 'displayDateEnd']
    }
  }
)
```

## 七、4 个 dashboard 薄壳示例

### BrazilDashboard

```vue
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :sections="BRAZIL_CHAIN_SECTIONS"
    skeleton-rows="8"
    empty-title="暂无数据"
    empty-description="巴西产业数据暂不可用"
    @retry="onRetry"
  >
    <!-- B3 默认月初始化需要 downstreamRef -->
    <template #section-downstream="{ data }">
      <BrazilDownstream ref="downstreamRef" :data="data" />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  import { computed, ref, watch, nextTick } from 'vue'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import BaseDashboard from './BaseDashboard.vue'
  import { BRAZIL_CHAIN_SECTIONS } from './chain-sections'
  import BrazilDownstream from '../brazil/BrazilDownstream.vue'

  defineOptions({ name: 'BrazilDashboard' })

  const store = useCattleGlobalStore()
  const data = computed(() => store.dashboardData.brazil)
  const loading = computed(() => store.dashboardLoading.brazil)
  const error = computed(() => store.dashboardError.brazil)

  const downstreamRef = ref<InstanceType<typeof BrazilDownstream> | null>(null)

  // 初始化 B3 默认月
  watch(
    () => data.value,
    async (newData) => {
      if (newData) {
        await nextTick()
        downstreamRef.value?.initB3DefaultMonth(newData)
      }
    }
  )

  function onRetry() {
    store.loadTabData('brazil', { force: true })
  }
</script>
```

### ClimateDashboard

```vue
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :sections="CLIMATE_CHAIN_SECTIONS"
    skeleton-rows="4"
    empty-title="暂无气候数据"
    @retry="onRetry"
  >
    <!-- 速查卡插槽 -->
    <template #impact>
      <div class="climate-dashboard__impact">
        <div class="climate-dashboard__impact-title">气候信号 → 牧区影响 速查</div>
        <div class="climate-dashboard__impact-grid">
          <!-- ... 速查内容 ... -->
        </div>
      </div>
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import BaseDashboard from './BaseDashboard.vue'
  import { CLIMATE_CHAIN_SECTIONS } from './chain-sections'

  defineOptions({ name: 'ClimateDashboard' })

  const store = useCattleGlobalStore()
  const data = computed(() => store.dashboardData.climate)
  const loading = computed(() => store.dashboardLoading.climate)
  const error = computed(() => store.dashboardError.climate)

  function onRetry() {
    store.loadTabData('climate', { force: true })
  }
</script>
```

## 八、index.vue 简化

```vue
<template>
  <div class="cattle-global-v2">
    <!-- header 部分保持不变 -->
    <header class="cgv2-header">...</header>

    <!-- 数据区域 -->
    <div class="cgv2-data-area">
      <DashboardForTab :tab="activeTab" />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted } from 'vue'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import DashboardForTab from './components/dashboard/DashboardForTab.vue'

  const store = useCattleGlobalStore()
  const activeTab = ref<OuterTabName>('brazil')

  // 切 tab / 改日期 → 触发加载
  watch(
    [activeTab, () => store.displayDateStart, () => store.displayDateEnd],
    ([tab]) => {
      if (tab) store.loadTabData(tab)
    },
    { immediate: true }
  )
</script>
```

## 九、扩展性验证

### 9.1 加一个新国家（如"巴拉圭"）

- `chain-sections.ts` 加 `PARAGUAY_CHAIN_SECTIONS`（或复用 `COUNTRY_CHAIN_SECTIONS`）
- `dashboard-loaders.ts` 加 `paraguay: (s, e) => aggregateCountryData('paraguay', s, e)`
- `index.vue` outerTabs 加一项
- **无需新建 dashboard 文件**（CountryDashboard 已通用）

### 9.2 加一个新链段（如"库存"）

- `chain-sections.ts` 在 `COUNTRY_CHAIN_SECTIONS` 加一项
- **无需修改任何 dashboard 文件**

### 9.3 加一个新专题 Tab（如"贸易分析"）

- 新建 `TradeDashboard.vue`（薄壳）
- `chain-sections.ts` 加 `TRADE_CHAIN_SECTIONS`
- `dashboard-loaders.ts` 加 `trade: loadTradeData`
- `DashboardForTab.vue` 加一个分支

## 十、风险与缓解

| 风险 | 缓解措施 |
| --- | --- |
| 4 个 dashboard 改完显示偏差 | 备份到桌面；逐 dashboard 提交；每个提交后 vue-tsc + 手动视觉对比 |
| 异步加载 + slot + 响应式组合的隐式行为差异 | 保留所有 props API；BaseDashboard 全部用 `v-model:open` 响应式 |
| Pinia store 改字段名破坏现有调用方 | 扩展而非替换；保持 displayDateStart/End 字段不动 |
| 链段配置改了顺序导致展开状态错位 | `defaultOpen` 是 per-section 显式声明，不依赖顺序 |
| 模板重构导致子组件 props 接收不到 | BaseDashboard 用 v-bind 透传所有 props |

## 十一、备份策略

动手前在桌面创建备份目录：

```powershell
$dest = "C:\Users\Scarcity\Desktop\backup-cattle-global-arch-2026-07-10"
New-Item -ItemType Directory -Path $dest -Force

# 备份 4 个现有 dashboard
Copy-Item "src\views\market-analysis\cattle-global\components\ArgentinaDashboard.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\BrazilDashboard.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\CountryDashboard.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\ClimateDashboard.vue" $dest

# 备份入口 + 共享组件
Copy-Item "src\views\market-analysis\cattle-global\index.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\charts\SubTabContent.vue" $dest
Copy-Item "src\store\modules\cattle-global*" $dest
```

## 十二、实施顺序

| 步骤 | 操作 | 提交 |
| --- | --- | --- |
| 1 | 备份到桌面 | (不提交) |
| 2 | 扩展 store (新增 dashboardData/Loading/Error/Timestamp + loadTabData) | `refactor(cattle-global): extend store with per-tab data state` |
| 3 | 新建 `chain-sections.ts` + `dashboard-loaders.ts` | `refactor(cattle-global): centralize chain section config` |
| 4 | 新建 `BaseDashboard.vue` | `refactor(cattle-global): add BaseDashboard shell` |
| 5 | 重构 `CountryDashboard` | `refactor(cattle-global): migrate CountryDashboard to BaseDashboard` |
| 6 | 重构 `BrazilDashboard`（带 #section-downstream 插槽） | `refactor(cattle-global): migrate BrazilDashboard to BaseDashboard` |
| 7 | 重构 `ArgentinaDashboard` | `refactor(cattle-global): migrate ArgentinaDashboard to BaseDashboard` |
| 8 | 重构 `ClimateDashboard`（带 #impact 插槽） | `refactor(cattle-global): migrate ClimateDashboard to BaseDashboard` |
| 9 | 新建 `DashboardForTab.vue` | `refactor(cattle-global): add DashboardForTab router component` |
| 10 | 简化 `index.vue` | `refactor(cattle-global): simplify index.vue to delegate to store` |
| 11 | 删除 `SubTabContent.vue`（已被 COUNTRY_CHAIN_SECTIONS 取代） | `refactor(cattle-global): remove SubTabContent (superseded)` |
| 12 | 回归测试 + 视觉对比 | (不提交) |

## 十三、兼容性保证（视觉一致）

| 现有行为 | 重构后如何保持 |
| --- | --- |
| Brazil 下游 B3 默认月份 | `#section-downstream` 插槽 + downstreamRef 保留 |
| Climate "影响传导速查卡" | `#impact` 插槽 |
| Argentina/Brazil `downstream=false` 默认折叠 | sections 数组的 `defaultOpen: false` |
| Climate E 段默认折叠 | CLIMATE_CHAIN_SECTIONS 中 `defaultOpen: false` |
| 各国 skeleton rows 差异 | `skeletonRows` prop |
| 各国 empty 文案差异 | `emptyTitle/Description` prop |
| `defineAsyncComponent` 异步加载 | sections[].component 可为 `() => import(...)` |
| Country 5 段默认全展开 | COUNTRY_CHAIN_SECTIONS 全部 `defaultOpen: true` |
| Climate 错误态不存在 | 保持 BaseDashboard 的错误态兜底（行为更安全） |
| Date range 变化触发 reload | `watch([activeTab, dateStart, dateEnd])` 在 index.vue |

## 十四、参考

- 现有架构相关 ADR: `artifacts/ADR-005-frontend-data-access-standard.md`
- cattle-global 类型: `src/types/cattle-global.ts`
- 现有 store: `src/store/modules/cattle-global.ts`
- 现有 aggregator: `src/utils/cattle-global/country-aggregator.ts`
- 现有 Argentina 加载器: `src/utils/cattle-global/argentina-data.ts`
