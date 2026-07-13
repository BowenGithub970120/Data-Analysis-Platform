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

      <!-- 中：全部 Tab 横向铺开（国家用国旗 icon） -->
      <nav class="cgv2-header__nav" aria-label="区域导航">
        <button
          v-for="tab in outerTabs"
          :key="tab.name"
          class="cgv2-tab-btn"
          :class="{ 'cgv2-tab-btn--active': activeTab === tab.name }"
          @click="onTabChange(tab.name)"
        >
          <span v-if="countryFlagMap[tab.name as CountryId]" class="cgv2-tab-btn__icon">
            {{ countryFlagMap[tab.name as CountryId] }}
          </span>
          <span v-else-if="tab.name === 'climate'" class="cgv2-tab-btn__icon">🌤️</span>
          <span v-else-if="tab.name === 'global'" class="cgv2-tab-btn__icon">🌍</span>
          <span class="cgv2-tab-btn__label">{{ tab.shortLabel }}</span>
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
            <span class="cgv2-timestamp__text"> 更新于 {{ formatRelativeTime(lastUpdated) }} </span>
            <button
              v-if="isDataStale"
              class="cgv2-timestamp__refresh"
              title="刷新数据"
              @click="refreshCurrentTab"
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
      <span v-else-if="activeTab === 'climate'" class="cgv2-page-title__meta"
        >气候与 ENSO 指标</span
      >
    </div>

    <!-- 数据区域：统一由 DashboardForTab 路由 -->
    <div class="cgv2-data-area">
      <DashboardForTab :tab="activeTab" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * Cattle Global 行情仪表盘 v3.0 — 架构统一版
   *
   * 重构点：
   *   1. 4 个 Dashboard 统一通过 DashboardForTab 路由（数据/状态/重试 全部走 Pinia store）
   *   2. 移除了 4 个 defineAsyncComponent + 手写加载逻辑
   *   3. 切 Tab → 自动读 store 缓存；日期变化 → 触发 loadTabData(force)
   *   4. 各 dashboard 通过 BaseDashboard 统一渲染 4 状态（loading/error/empty/data）
   */
  defineOptions({ name: 'CattleGlobalChartsOverview' })

  import { ref, computed, onMounted, watch } from 'vue'
  import dayjs from 'dayjs'
  import type { CountryId, OuterTabName, OuterTabConfig } from '@/types/cattle-global'
  import { formatRelativeTime, isDataStale as checkStale } from '@/utils/cattle-global/formatters'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import DashboardForTab from './components/dashboard/DashboardForTab.vue'
  // 副作用 import：触发 registerDashboardLoader 把 9 个 tab 的 loader 注册到 store
  import './components/dashboard/dashboard-loaders'

  const cattleStore = useCattleGlobalStore()

  // ── Tab 配置 ──

  const outerTabs: OuterTabConfig[] = [
    { name: 'brazil', label: '巴西', shortLabel: '巴西', countryId: 'brazil', hasSubTabs: true },
    {
      name: 'argentina',
      label: '阿根廷',
      shortLabel: '阿根廷',
      countryId: 'argentina',
      hasSubTabs: true
    },
    {
      name: 'uruguay',
      label: '乌拉圭',
      shortLabel: '乌拉圭',
      countryId: 'uruguay',
      hasSubTabs: true
    },
    { name: 'usa', label: '美国', shortLabel: '美国', countryId: 'usa', hasSubTabs: true },
    {
      name: 'canada',
      label: '加拿大',
      shortLabel: '加拿大',
      countryId: 'canada',
      hasSubTabs: true
    },
    {
      name: 'australia',
      label: '澳大利亚',
      shortLabel: '澳大利亚',
      countryId: 'australia',
      hasSubTabs: true
    },
    {
      name: 'new_zealand',
      label: '新西兰',
      shortLabel: '新西兰',
      countryId: 'new_zealand',
      hasSubTabs: true
    },
    { name: 'europe', label: '欧盟', shortLabel: '欧盟', countryId: 'europe', hasSubTabs: true },
    { name: 'uk', label: '英国', shortLabel: '英国', countryId: 'uk', hasSubTabs: true },
    { name: 'climate', label: '气候分析', shortLabel: '气候', countryId: null, hasSubTabs: false },
    {
      name: 'global',
      label: '全球供需平衡表',
      shortLabel: '全球供需平衡表',
      countryId: null,
      hasSubTabs: false
    }
  ]

  /** 国家Tab（不含气候和全球） */
  const countryTabs = computed(() => outerTabs.filter((t) => t.countryId !== null))

  /** 专题Tab（气候 + 全球） */
  const specialTabs = computed(() => outerTabs.filter((t) => t.countryId === null))

  /** 国家 Tab 的国旗 emoji 映射 */
  const countryFlagMap: Record<CountryId, string> = {
    brazil: '🇧🇷',
    argentina: '🇦🇷',
    uruguay: '🇺🇾',
    usa: '🇺🇸',
    canada: '🇨🇦',
    australia: '🇦🇺',
    new_zealand: '🇳🇿',
    europe: '🇪🇺',
    uk: '🇬🇧'
  }

  // ── 响应式状态 ──

  const activeTab = ref<OuterTabName>('brazil')
  // 时间戳直接从 store 读（per-tab 缓存独立）
  const lastUpdated = computed(() => cattleStore.dashboardTimestamp[activeTab.value] ?? null)

  // ── 全局日期范围 ──

  /** 日期选择器的值（YYYY-MM 格式） */
  const DEFAULT_START = dayjs().subtract(3, 'year').startOf('month').format('YYYY-MM')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

  const dateRange = ref<[string, string] | null>(null)

  /** 初始化日期范围：从 store 恢复，否则默认最近5年 */
  function initDateRange(): void {
    if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
      dateRange.value = [
        dayjs(cattleStore.displayDateStart).format('YYYY-MM'),
        dayjs(cattleStore.displayDateEnd).format('YYYY-MM')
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

  // 日期范围变化 → 强制刷新当前 tab
  watch(
    () => [cattleStore.displayDateStart, cattleStore.displayDateEnd],
    () => {
      cattleStore.loadTabData(activeTab.value, { force: true })
    }
  )

  // 当前 Tab 标签文案
  const activeTabLabel = computed(() => {
    const tab = outerTabs.find((t) => t.name === activeTab.value)
    return tab?.label ?? activeTab.value
  })

  const isCountryTab = computed<boolean>(() => {
    const tabConfig = outerTabs.find((t) => t.name === activeTab.value)
    return tabConfig !== undefined && tabConfig.countryId !== null
  })

  const isDataStale = computed(() => checkStale(lastUpdated.value, 1))

  // ── Tab 切换回调（缓存命中时不重载） ──

  function onTabChange(tabName: string | OuterTabName): void {
    const name = String(tabName) as OuterTabName
    if (name === activeTab.value) return
    activeTab.value = name
    // 切到未访问过的 tab → 触发加载（已访问过则走 store 缓存，跳过）
    cattleStore.loadTabData(name)
  }

  // ── 刷新当前 tab（强制重载） ──

  function refreshCurrentTab(): void {
    cattleStore.loadTabData(activeTab.value, { force: true })
  }

  // ── 首屏激活 ──

  onMounted(async () => {
    initDateRange()
    // 预加载首个 tab（其余 tab 在用户切换时按需加载）
    await cattleStore.loadTabData(activeTab.value)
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
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
  }

  .cgv2-header__current {
    display: flex;
    gap: 8px;
    align-items: center;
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
        box-shadow: 0 0 0 1px var(--art-primary, #5b8def) inset;
      }
    }
  }

  // ── 桌面端导航：全部 Tab 横向铺开 ──

  .cgv2-header__nav {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    gap: 6px;
    justify-content: center;
  }

  .cgv2-tab-btn {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--text-secondary);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm);
    transition: all 0.2s ease;

    &:hover {
      color: var(--art-primary, #5b8def);
      background: var(--art-primary-10, rgb(91 141 239 / 10%));
      border-color: var(--art-primary, #5b8def);
    }

    &--active {
      font-weight: 600;
      color: var(--art-primary, #5b8def);
      background: var(--art-primary-10, rgb(91 141 239 / 10%));
      border-color: var(--art-primary, #5b8def);
    }
  }

  .cgv2-tab-btn__icon {
    font-size: 14px;
    line-height: 1;
  }

  .cgv2-tab-btn__label {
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
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    transition: all 0.2s ease;

    &:hover {
      color: var(--text-primary);
    }

    &--active {
      color: var(--art-primary, #5b8def);
      border-bottom-color: var(--art-primary, #5b8def);
    }
  }

  // ── 数据时间戳 + 日期选择器 ──

  .cgv2-header__controls {
    display: flex;
    flex-shrink: 0;
    gap: 12px;
    align-items: center;
  }

  .cgv2-date-range {
    display: flex;
    gap: 6px;
    align-items: center;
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
    gap: 6px;
    align-items: center;
    padding: 4px 10px;
    font-size: 12px;
    color: var(--text-muted);
    background: var(--bg-secondary, #f5f7fa);
    border-radius: var(--radius-sm);

    &--stale {
      color: var(--art-warning, #f59e0b);
      background: rgb(245 158 11 / 8%);
    }

    &--loading {
      color: var(--text-muted);
    }
  }

  .cgv2-timestamp__dot {
    flex-shrink: 0;
    width: 6px;
    height: 6px;
    background: var(--art-success, #22c55e);
    border-radius: 50%;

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
    font-size: 11px;
    color: inherit;
    cursor: pointer;
    background: transparent;
    border: 1px solid currentcolor;
    border-radius: var(--radius-xs);
    transition: all 0.15s ease;

    &:hover {
      color: #fff;
      background: var(--art-warning, #f59e0b);
      border-color: var(--art-warning, #f59e0b);
    }
  }

  // ── 数据区域 ──

  .cgv2-data-area {
    width: 100%;
  }

  .cgv2-page-title {
    display: flex;
    gap: 12px;
    align-items: baseline;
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

  // ── 响应式 ──

  @media (width <= 1023.98px) {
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

  @media (width <= 767.98px) {
    .cgv2-header {
      flex-direction: column;
      gap: 8px;
      align-items: stretch;
      padding: 8px 12px;
    }

    .cgv2-header__controls {
      flex-wrap: wrap;
      gap: 6px;
      justify-content: flex-end;
    }

    .cgv2-header__timestamp {
      align-self: flex-end;
    }

    .cgv2-date-range {
      flex: 1;
      min-width: 0;
    }
  }

  // ── 动画 ──

  @keyframes pulse {
    0%,
    100% {
      opacity: 1;
    }

    50% {
      opacity: 0.4;
    }
  }
</style>

<style lang="scss">
  // ── 日期选择器弹窗：贴近右边缘，避免遮挡内容 ──
  .cgv2-date-popper {
    // 不做强制偏移，由 ElDatePicker 根据视口自动计算
    // 保留此 class 以便后续定制
  }
</style>
