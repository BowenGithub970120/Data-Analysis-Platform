<template>
  <div class="cattle-global-v2">
    <!-- 页面头部：导航 + 日期选择器 + 时间戳 -->
    <header class="cgv2-header">
      <!-- 左：当前区域（标签 + 国家下拉） -->
      <div class="cgv2-header__current">
        <span class="cgv2-header__current-label">当前</span>
        <ElSelect
          v-model="activeTab"
          class="cgv2-country-select"
          popper-class="cgv2-country-popper"
          @change="onTabChange"
        >
          <ElOptionGroup label="主要出口国">
            <ElOption
              v-for="tab in countryTabs"
              :key="tab.name"
              :label="tab.label"
              :value="tab.name"
            />
          </ElOptionGroup>
          <ElOptionGroup label="专题分析">
            <ElOption
              v-for="tab in specialTabs"
              :key="tab.name"
              :label="tab.label"
              :value="tab.name"
            />
          </ElOptionGroup>
        </ElSelect>
      </div>

      <!-- 中：常用分类快捷入口 -->
      <nav class="cgv2-header__quick-nav" aria-label="常用区域">
        <button
          v-for="tab in quickNavTabs"
          :key="tab.name"
          class="cgv2-quick-btn"
          :class="{ 'cgv2-quick-btn--active': activeTab === tab.name }"
          @click="onTabChange(tab.name)"
        >
          <span class="cgv2-quick-btn__icon">{{ tab.icon }}</span>
          <span class="cgv2-quick-btn__label">{{ tab.shortLabel }}</span>
        </button>
      </nav>

      <!-- 右：数据周期 + 时间戳 -->
      <div class="cgv2-header__controls">
        <div class="cgv2-date-range">
          <span class="cgv2-date-range__label">数据周期：</span>
          <ElDatePicker
            v-model="dateRange"
            type="monthrange"
            range-separator="至"
            start-placeholder="开始月份"
            end-placeholder="结束月份"
            format="YYYY-MM"
            value-format="YYYY-MM"
            :clearable="true"
            size="small"
            style="width: 220px"
            popper-class="cgv2-date-popper"
            @change="onDateRangeChange"
          />
        </div>
        <div class="cgv2-header__timestamp">
          <span
            v-if="lastUpdated"
            class="cgv2-timestamp"
            :class="{ 'cgv2-timestamp--stale': isDataStale }"
          >
            <span class="cgv2-timestamp__dot" />
            <span class="cgv2-timestamp__text">
              更新于 {{ formatRelativeTime(lastUpdated) }}
            </span>
            <button
              v-if="isDataStale"
              class="cgv2-timestamp__refresh"
              @click="refreshCurrentTab"
              title="刷新数据"
            >
              刷新
            </button>
          </span>
          <span v-else class="cgv2-timestamp cgv2-timestamp--loading">
            <span class="cgv2-timestamp__dot" />
            加载中...
          </span>
        </div>
      </div>
    </header>

    <!-- 页面标题：当前选中的区域 -->
    <div class="cgv2-page-title">
      <h2 class="cgv2-page-title__text">{{ activeTabLabel }}</h2>
      <span v-if="isCountryTab" class="cgv2-page-title__meta">国家 / 地区概览</span>
      <span v-else-if="activeTab === 'climate'" class="cgv2-page-title__meta">气候与 ENSO 指标</span>
      <span v-else-if="activeTab === 'global'" class="cgv2-page-title__meta">全球牛肉生产与存栏</span>
    </div>

    <!-- 国家 Tab 内容 -->
    <div v-show="isCountryTab" class="cgv2-data-area">
      <template v-if="countryTabMounted">
        <!-- 巴西专属仪表盘 -->
        <BrazilDashboard v-if="activeTab === 'brazil'" />
        <!-- 阿根廷专属仪表盘 -->
        <ArgentinaDashboard v-else-if="activeTab === 'argentina'" />
        <!-- 其他国家通用仪表盘 -->
        <CountryDashboard
          v-else
          :country-id="activeTab as CountryId"
          :date-start="cattleStore.displayDateStart"
          :date-end="cattleStore.displayDateEnd"
        />
      </template>
      <div v-else class="cgv2-skeleton">
        <ElSkeleton :rows="8" animated />
      </div>
    </div>

    <!-- 气候 Tab 内容 -->
    <div v-show="activeTab === 'climate'" class="cgv2-data-area">
      <ClimateDashboard
        :data="filteredClimateData"
        :loading="climateLoading"
        :date-start="cattleStore.displayDateStart"
        :date-end="cattleStore.displayDateEnd"
      />
    </div>

    <!-- 全球 Tab 内容 -->
    <div v-show="activeTab === 'global'" class="cgv2-data-area">
      <div v-if="globalLoading" class="cgv2-skeleton">
        <ElSkeleton :rows="6" animated />
      </div>
      <div v-else-if="globalData" class="cgv2-global">
        <!-- 年份筛选工具栏 -->
        <div class="cgv2-global__toolbar">
          <div class="cgv2-global__toolbar-left">
            <span class="cgv2-global__toolbar-label">年份范围</span>
            <ElSlider
              v-model="globalYearRange"
              :min="globalYearMin"
              :max="globalYearMax"
              range
              :marks="globalYearMarks"
              class="cgv2-global__year-slider"
              @change="onGlobalYearChange"
            />
          </div>
          <span class="cgv2-global__toolbar-hint">
            {{ globalYearRange[0] }} — {{ globalYearRange[1] }}
          </span>
        </div>

        <!-- KPI 卡片（可点击联动） -->
        <div class="cgv2-global__kpi-row">
          <div
            v-for="kpi in globalKpis"
            :key="kpi.label"
            class="cgv2-global__kpi"
            :class="{ 'cgv2-global__kpi--active': highlightedCountry === kpi.highlightKey }"
            @click="highlightCountry(kpi.highlightKey)"
          >
            <span class="cgv2-global__kpi-label">{{ kpi.label }}</span>
            <span class="cgv2-global__kpi-value">{{ formatNum(kpi.value) }}</span>
            <span class="cgv2-global__kpi-unit">{{ kpi.unit }}</span>
          </div>
        </div>

        <!-- 各国牛肉产量对比 -->
        <ChartCard
          title="各国牛肉产量对比"
          :option="beefProductionBarOption"
          :meta="GLOBAL_META.beefProduction"
          height="400px"
        />

        <!-- 全球产量趋势 -->
        <ChartCard
          title="全球牛肉产量趋势"
          :option="globalBeefTrendAreaOption"
          :meta="GLOBAL_META.globalBeefTrend"
          height="360px"
        />

        <!-- 各国存栏量对比 -->
        <ChartCard
          title="各国牛存栏量对比"
          :option="cattleStocksBarOption"
          :meta="GLOBAL_META.cattleStocks"
          height="400px"
        />
      </div>
      <div v-else class="cgv2-placeholder">
        <el-empty description="全球数据加载失败" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * Cattle Global 行情仪表盘 v2.1 — 响应式优化版
   *
   * 优化点：
   *   1. 外层Tab从ElTabs card型 → 响应式导航（桌面端下拉+快捷按钮，移动端横向滚动）
   *   2. 全球Tab增加年份范围筛选器 + KPI卡片点击联动
   *   3. 添加数据更新时间戳
   *   4. 统一格式化函数 → formatters.ts
   *   5. 修复硬编码色值 → CSS变量
   */
  defineOptions({ name: 'CattleGlobalChartsOverview' })

  import { ref, shallowRef, computed, onMounted, watch, defineAsyncComponent } from 'vue'
  import dayjs from 'dayjs'
  import type { CountryId, OuterTabName, OuterTabConfig, ClimateData, PricePoint } from '@/types/cattle-global'
  import { aggregateClimateData, aggregateGlobalData, type GlobalOverviewData, GLOBAL_META } from '@/utils/cattle-global/country-aggregator'
  // PR-3 (A1): 移除静态 import { buildAreaChart, buildGlobalBarOption }，
  // 改为在 watcher 内 dynamic import，避免 cattle-global 首屏拉取 echarts-builder 全量
  import { formatNum, formatRelativeTime, isDataStale as checkStale } from '@/utils/cattle-global/formatters'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  // PR-3 (A5): 直接 import _shared/ChartTableCard，避免走 compat 壳
  import ChartCard from '../_shared/ChartTableCard.vue'

  // PR-3 (A1): 3 个 Dashboard 改为 defineAsyncComponent 异步加载。
  // 切换 Tab 时按需拉取对应 chunk，首屏只加载活跃 Tab。
  const BrazilDashboard = defineAsyncComponent(
    () => import('./components/BrazilDashboard.vue')
  )
  const ArgentinaDashboard = defineAsyncComponent(
    () => import('./components/ArgentinaDashboard.vue')
  )
  const CountryDashboard = defineAsyncComponent(
    () => import('./components/CountryDashboard.vue')
  )
  const ClimateDashboard = defineAsyncComponent(
    () => import('./components/ClimateDashboard.vue')
  )

  const cattleStore = useCattleGlobalStore()

  // ── Tab 配置 ──

  const outerTabs: OuterTabConfig[] = [
    { name: 'brazil',       label: '巴西',       shortLabel: '巴西',   countryId: 'brazil',       hasSubTabs: true },
    { name: 'argentina',    label: '阿根廷',     shortLabel: '阿根廷', countryId: 'argentina',    hasSubTabs: true },
    { name: 'uruguay',      label: '乌拉圭',     shortLabel: '乌拉圭', countryId: 'uruguay',      hasSubTabs: true },
    { name: 'usa',          label: '美国',       shortLabel: '美国',   countryId: 'usa',          hasSubTabs: true },
    { name: 'canada',       label: '加拿大',     shortLabel: '加拿大', countryId: 'canada',       hasSubTabs: true },
    { name: 'australia',    label: '澳大利亚',   shortLabel: '澳大利亚', countryId: 'australia',  hasSubTabs: true },
    { name: 'new_zealand',  label: '新西兰',     shortLabel: '新西兰', countryId: 'new_zealand',  hasSubTabs: true },
    { name: 'europe',       label: '欧盟',       shortLabel: '欧盟',   countryId: 'europe',       hasSubTabs: true },
    { name: 'climate',      label: '气候分析',   shortLabel: '气候',   countryId: null,           hasSubTabs: false },
    { name: 'global',       label: '全球总览',   shortLabel: '全球',   countryId: null,           hasSubTabs: false },
  ]

  /** 国家Tab（不含气候和全球） */
  const countryTabs = computed(() =>
    outerTabs.filter((t) => t.countryId !== null)
  )

  /** 专题Tab（气候 + 全球） */
  const specialTabs = computed(() =>
    outerTabs.filter((t) => t.countryId === null)
  )

  /** 快捷导航按钮（桌面端常用入口） */
  const quickNavTabs = [
    { name: 'brazil' as OuterTabName, label: '巴西', shortLabel: '巴西', icon: '🇧🇷' },
    { name: 'usa' as OuterTabName, label: '美国', shortLabel: '美国', icon: '🇺🇸' },
    { name: 'australia' as OuterTabName, label: '澳大利亚', shortLabel: '澳洲', icon: '🇦🇺' },
    { name: 'climate' as OuterTabName, label: '气候分析', shortLabel: '气候', icon: '🌤️' },
    { name: 'global' as OuterTabName, label: '全球总览', shortLabel: '全球', icon: '🌍' },
  ]

  // ── 响应式状态 ──

  const activeTab = ref<OuterTabName>('brazil')
  const climateData = ref<ClimateData | null>(null)
  const climateLoading = ref(false)
  const globalData = ref<GlobalOverviewData | null>(null)
  const globalLoading = ref(false)
  const countryTabMounted = ref(false)
  const lastUpdated = ref<string | null>(null)

  // ── 全局日期范围 ──

  /** 日期选择器的值（YYYY-MM 格式） */
  const DEFAULT_START = dayjs().subtract(5, 'year').startOf('month').format('YYYY-MM')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

  const dateRange = ref<[string, string] | null>(null)

  /** 初始化日期范围：从 store 恢复，否则默认最近5年 */
  function initDateRange(): void {
    if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
      dateRange.value = [
        dayjs(cattleStore.displayDateStart).format('YYYY-MM'),
        dayjs(cattleStore.displayDateEnd).format('YYYY-MM'),
      ]
    } else {
      dateRange.value = [DEFAULT_START, DEFAULT_END]
      cattleStore.displayDateStart = dayjs(DEFAULT_START).startOf('month').format('YYYY-MM-DD')
      cattleStore.displayDateEnd = dayjs(DEFAULT_END).endOf('month').format('YYYY-MM-DD')
    }
  }

  function onDateRangeChange(val: [string, string] | null): void {
    if (val && val.length === 2) {
      cattleStore.displayDateStart = dayjs(val[0]).startOf('month').format('YYYY-MM-DD')
      cattleStore.displayDateEnd = dayjs(val[1]).endOf('month').format('YYYY-MM-DD')
    } else {
      cattleStore.displayDateStart = null
      cattleStore.displayDateEnd = null
    }
  }

  /** 按日期范围过滤 PricePoint 数组 */
  function filterByDateRange<T extends { date: string }>(items: T[]): T[] {
    const start = cattleStore.displayDateStart
    const end = cattleStore.displayDateEnd
    if (!start && !end) return items
    return items.filter((item) => {
      if (start && item.date < start) return false
      if (end && item.date > end) return false
      return true
    })
  }

  /** 过滤后的气候数据 */
  const filteredClimateData = computed(() => {
    if (!climateData.value) return null
    return {
      temperature: filterByDateRange(climateData.value.temperature),
      precipitation: filterByDateRange(climateData.value.precipitation),
      enso: filterByDateRange(climateData.value.enso),
    }
  })

  // 监听日期变化自动刷新气候数据时间戳
  watch(
    () => [cattleStore.displayDateStart, cattleStore.displayDateEnd],
    () => { updateTimestamp() }
  )

  // ── 全球Tab交互状态 ──

  const globalYearRange = ref<[number, number]>([2000, 2024])
  const globalYearMin = ref(1961)
  const globalYearMax = ref(2024)
  const highlightedCountry = ref<string | null>(null)

  /** 当前 Tab 标签文案 */
  const activeTabLabel = computed(() => {
    const tab = outerTabs.find((t) => t.name === activeTab.value)
    return tab?.label ?? activeTab.value
  })

  const isCountryTab = computed<boolean>(() => {
    const tabConfig = outerTabs.find((t) => t.name === activeTab.value)
    return tabConfig !== undefined && tabConfig.countryId !== null
  })

  const isDataStale = computed(() => checkStale(lastUpdated.value, 1))

  /** 全球Tab的KPI卡片（可点击联动） */
  const globalKpis = computed(() => {
    if (!globalData.value) return []
    const production = globalData.value.beefProduction
    const totalProduction = production.reduce((s, c) => s + c.value, 0)
    return [
      { label: '全球牛肉年产量', value: totalProduction, unit: '吨', highlightKey: 'total' },
      { label: '统计国家数', value: production.length, unit: '个', highlightKey: 'countries' },
      { label: '最大产出国', value: production.length > 0 ? Math.max(...production.map(c => c.value)) : 0, unit: '吨', highlightKey: 'max' },
    ]
  })

  /** 按年份筛选后的全球数据 */
  const filteredGlobalData = computed(() => {
    if (!globalData.value) return { beefProduction: [], globalBeefTrend: [], cattleStocks: [] }

    const [yearStart, yearEnd] = globalYearRange.value

    const filterByYear = (items: any[]) =>
      items.filter((item) => {
        const year = extractYear(item)
        return year >= yearStart && year <= yearEnd
      })

    return {
      beefProduction: globalData.value.beefProduction,
      globalBeefTrend: filterByYear(globalData.value.globalBeefTrend),
      cattleStocks: filterByYear(globalData.value.cattleStocks),
    }
  })

  /** 年份滑块刻度标记 */
  const globalYearMarks = computed(() => {
    const marks: Record<number, string> = {}
    const step = Math.ceil((globalYearMax.value - globalYearMin.value) / 4)
    for (let y = globalYearMin.value; y <= globalYearMax.value; y += step) {
      marks[y] = String(y)
    }
    return marks
  })

  // ── PR-3 (A1): 异步 echarts-builder 包装 ──
  // buildAreaChart / buildGlobalBarOption 只在全球 Tab 使用，
  // 故改为 dynamic import，让首屏不必拉取 echarts-builder.ts。
  // module 缓存：首次访问时 import，后续依赖更新时复用已加载模块。
  let _echartsBuilderPromise: Promise<typeof import('@/utils/cattle-global/echarts-builder')> | null = null
  function loadEchartsBuilder() {
    if (!_echartsBuilderPromise) {
      _echartsBuilderPromise = import('@/utils/cattle-global/echarts-builder')
    }
    return _echartsBuilderPromise
  }

  /** 各国牛肉产量对比 — 横向条形图（ref 而非 computed，watcher 内异步赋值） */
  const beefProductionBarOption = shallowRef<Record<string, unknown>>({})
  /** 全球牛肉产量趋势 — 面积折线图 */
  const globalBeefTrendAreaOption = shallowRef<Record<string, unknown>>({})
  /** 各国牛存栏量对比 — 横向条形图 */
  const cattleStocksBarOption = shallowRef<Record<string, unknown>>({})

  // 当 global Tab 首次被激活或数据/高亮变化时，加载 builder 并重算各 option
  watch(
    [activeTab, filteredGlobalData, highlightedCountry],
    async ([tab]) => {
      if (tab !== 'global') return
      try {
        const { buildAreaChart, buildGlobalBarOption } = await loadEchartsBuilder()
        beefProductionBarOption.value = buildGlobalBarOption(
          filteredGlobalData.value.beefProduction,
          highlightedCountry.value,
          GLOBAL_META.beefProduction
        )
        globalBeefTrendAreaOption.value = buildAreaChart(
          filteredGlobalData.value.globalBeefTrend,
          '全球牛肉产量 (吨)',
          undefined,
          GLOBAL_META.globalBeefTrend
        )
        cattleStocksBarOption.value = buildGlobalBarOption(
          filteredGlobalData.value.cattleStocks,
          highlightedCountry.value,
          GLOBAL_META.cattleStocks
        )
      } catch (e) {
        // 静默失败，option 保持空对象，ChartTableCard 会显示空态
        console.warn('[cattle-global] async echarts-builder load failed', e)
      }
    },
    { immediate: true }
  )

  // ── 数据提取辅助 ──

  function extractYear(item: any): number {
    if (item.date) {
      const y = parseInt(String(item.date).slice(0, 4), 10)
      if (!isNaN(y)) return y
    }
    if (item.year) return item.year
    return 0
  }

  // ── Tab 切换回调 ──

  function onTabChange(tabName: string | OuterTabName): void {
    const name = String(tabName) as OuterTabName
    if (name === activeTab.value) return
    activeTab.value = name

    if (isCountryTab.value && !countryTabMounted.value) {
      countryTabMounted.value = true
    }
    if (name === 'climate' && !climateData.value) {
      loadClimateData()
    }
    if (name === 'global' && !globalData.value) {
      loadGlobalData()
    }
  }

  async function loadClimateData(): Promise<void> {
    climateLoading.value = true
    try {
      climateData.value = await aggregateClimateData()
      updateTimestamp()
    } catch {
      climateData.value = null
    } finally {
      climateLoading.value = false
    }
  }

  async function loadGlobalData(): Promise<void> {
    globalLoading.value = true
    try {
      globalData.value = await aggregateGlobalData()
      updateTimestamp()
      // 根据实际数据调整年份范围
      if (globalData.value) {
        const years = [
          ...globalData.value.globalBeefTrend.map(extractYear),
          ...globalData.value.cattleStocks.map(extractYear),
        ].filter((y) => y > 0)
        if (years.length > 0) {
          globalYearMin.value = Math.min(...years)
          globalYearMax.value = Math.max(...years)
          globalYearRange.value = [globalYearMin.value, globalYearMax.value]
        }
      }
    } catch {
      globalData.value = null
    } finally {
      globalLoading.value = false
    }
  }

  // ── 全球Tab交互 ──

  function highlightCountry(key: string | null): void {
    highlightedCountry.value = highlightedCountry.value === key ? null : key
  }

  function onGlobalYearChange(): void {
    // 年份变化时，图表通过 filteredGlobalData 自动更新
  }

  // ── 刷新 ──

  function refreshCurrentTab(): void {
    if (activeTab.value === 'climate') {
      climateData.value = null
      loadClimateData()
    } else if (activeTab.value === 'global') {
      globalData.value = null
      loadGlobalData()
    } else if (isCountryTab.value) {
      // 国家Tab由CountryDashboard内部管理，这里只更新时间戳
      updateTimestamp()
    }
  }

  function updateTimestamp(): void {
    lastUpdated.value = new Date().toISOString()
  }

  // ── 首屏激活 ──

  onMounted(() => {
    initDateRange()
    countryTabMounted.value = true
    updateTimestamp()
  })
</script>

<style scoped lang="scss">
  .cattle-global-v2 {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-height: 100vh;
    padding: 16px;
    background: var(--bg-secondary, #f5f7fa);
  }

  // ── 页面头部 ──

  .cgv2-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 12px 16px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
    flex-wrap: wrap;
  }

  .cgv2-header__current {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .cgv2-header__current-label {
    font-size: 12px;
    color: var(--text-muted);
    white-space: nowrap;
  }

  .cgv2-header__country-select {
    min-width: 150px;
  }

  .cgv2-country-select {
    width: 100%;
    min-width: 150px;

    :deep(.el-input__wrapper) {
      background: var(--bg-secondary, #f5f7fa);
      border-radius: var(--radius-sm);
      box-shadow: none;
      transition: box-shadow 0.2s ease;

      &:hover {
        box-shadow: 0 0 0 1px var(--art-primary, #5B8DEF) inset;
      }
    }
  }

  // ── 桌面端导航 ──

  .cgv2-header__nav--desktop {
    display: none;
  }

  .cgv2-header__quick-nav {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }

  .cgv2-quick-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 6px 12px;
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm);
    background: transparent;
    color: var(--text-secondary);
    font-size: 13px;
    cursor: pointer;
    transition: all 0.2s ease;
    white-space: nowrap;

    &:hover {
      border-color: var(--art-primary, #5B8DEF);
      color: var(--art-primary, #5B8DEF);
      background: var(--art-primary-10, rgba(91, 141, 239, 0.1));
    }

    &--active {
      border-color: var(--art-primary, #5B8DEF);
      color: var(--art-primary, #5B8DEF);
      background: var(--art-primary-10, rgba(91, 141, 239, 0.1));
      font-weight: 600;
    }
  }

  .cgv2-quick-btn__icon {
    font-size: 14px;
    line-height: 1;
  }

  .cgv2-quick-btn__label {
    line-height: 1;
  }

  // ── 移动端标签栏 ──

  .cgv2-mobile-tabs {
    display: flex;
    gap: 0;
    overflow-x: auto;
    scrollbar-width: none;
    -ms-overflow-style: none;
    -webkit-overflow-scrolling: touch;

    &::-webkit-scrollbar {
      display: none;
    }
  }

  .cgv2-mobile-tab {
    flex-shrink: 0;
    padding: 8px 14px;
    border: none;
    border-bottom: 2px solid transparent;
    background: transparent;
    color: var(--text-secondary);
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.2s ease;
    white-space: nowrap;

    &:hover {
      color: var(--text-primary);
    }

    &--active {
      color: var(--art-primary, #5B8DEF);
      border-bottom-color: var(--art-primary, #5B8DEF);
    }
  }

  // ── 数据时间戳 + 日期选择器 ──

  .cgv2-header__controls {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-shrink: 0;
  }

  .cgv2-date-range {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .cgv2-date-range__label {
    font-size: 12px;
    color: var(--text-muted);
    white-space: nowrap;
  }

  .cgv2-header__timestamp {
    flex-shrink: 0;
  }

  .cgv2-timestamp {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: var(--radius-sm);
    background: var(--bg-secondary, #f5f7fa);
    font-size: 12px;
    color: var(--text-muted);

    &--stale {
      color: var(--art-warning, #f59e0b);
      background: rgba(245, 158, 11, 0.08);
    }

    &--loading {
      color: var(--text-muted);
    }
  }

  .cgv2-timestamp__dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--art-success, #22c55e);
    flex-shrink: 0;

    .cgv2-timestamp--stale & {
      background: var(--art-warning, #f59e0b);
    }

    .cgv2-timestamp--loading & {
      background: var(--text-muted);
      animation: pulse 1.5s ease-in-out infinite;
    }
  }

  .cgv2-timestamp__text {
    white-space: nowrap;
  }

  .cgv2-timestamp__refresh {
    padding: 2px 8px;
    border: 1px solid currentColor;
    border-radius: var(--radius-xs);
    background: transparent;
    color: inherit;
    font-size: 11px;
    cursor: pointer;
    transition: all 0.15s ease;

    &:hover {
      background: var(--art-warning, #f59e0b);
      color: #fff;
      border-color: var(--art-warning, #f59e0b);
    }
  }

  // ── 数据区域 ──

  .cgv2-data-area {
    width: 100%;
  }

  .cgv2-page-title {
    display: flex;
    align-items: baseline;
    gap: 12px;
  }

  .cgv2-page-title__text {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
    color: var(--text-primary);
  }

  .cgv2-page-title__meta {
    font-size: 13px;
    color: var(--text-muted);
  }

  .cgv2-skeleton {
    padding: 24px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
  }

  .cgv2-placeholder {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
  }

  // ── 全球Tab ──

  .cgv2-global {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .cgv2-global__toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 12px 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-md);
  }

  .cgv2-global__toolbar-left {
    display: flex;
    align-items: center;
    gap: 12px;
    flex: 1;
  }

  .cgv2-global__toolbar-label {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
    white-space: nowrap;
  }

  .cgv2-global__year-slider {
    flex: 1;
    max-width: 400px;
  }

  .cgv2-global__toolbar-hint {
    font-size: 12px;
    color: var(--text-muted);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .cgv2-global__kpi-row {
    display: flex;
    gap: 12px;
  }

  .cgv2-global__kpi {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 14px 20px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-md);
    flex: 1;
    cursor: pointer;
    transition: all 0.2s ease;

    &:hover {
      border-color: var(--art-primary, #5B8DEF);
      box-shadow: var(--shadow-sm);
    }

    &--active {
      border-color: var(--art-primary, #5B8DEF);
      background: var(--art-primary-10, rgba(91, 141, 239, 0.08));
      box-shadow: 0 0 0 1px var(--art-primary, #5B8DEF) inset;
    }
  }

  .cgv2-global__kpi-label {
    font-size: 12px;
    color: var(--text-muted);
  }

  .cgv2-global__kpi-value {
    font-size: 22px;
    font-weight: 700;
    color: var(--text-primary);
    font-variant-numeric: tabular-nums;
  }

  .cgv2-global__kpi-unit {
    font-size: 12px;
    color: var(--text-muted);
  }

  // ── 响应式 ──

  @media (max-width: 1023.98px) {
    .cgv2-header__quick-nav {
      display: none;
    }

    .cgv2-header__current {
      flex: 1;
    }

    .cgv2-header__controls {
      gap: 8px;
    }

    .cgv2-date-range__label {
      display: none;
    }
  }

  @media (max-width: 767.98px) {
    .cgv2-header {
      flex-direction: column;
      align-items: stretch;
      gap: 8px;
      padding: 8px 12px;
    }

    .cgv2-header__controls {
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: 6px;
    }

    .cgv2-header__timestamp {
      align-self: flex-end;
    }

    .cgv2-date-range {
      flex: 1;
      min-width: 0;
    }

    .cgv2-global__kpi-row {
      flex-direction: column;
    }

    .cgv2-global__toolbar-left {
      flex-direction: column;
      align-items: flex-start;
      gap: 8px;
    }

    .cgv2-global__year-slider {
      max-width: 100%;
      width: 100%;
    }
  }

  // ── 动画 ──

  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.4; }
  }
</style>

<style lang="scss">
  // ── 日期选择器弹窗：贴近右边缘，避免遮挡内容 ──
  .cgv2-date-popper {
    // 不做强制偏移，由 ElDatePicker 根据视口自动计算
    // 保留此 class 以便后续定制
  }
</style>
