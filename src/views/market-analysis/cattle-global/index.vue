<template>
  <div class="cattle-global-v2">
    <!-- 页面头部：导航 + 日期选择器 + 时间戳 -->
    <CattleGlobalHeader
      v-model:active-tab="activeTab"
      v-model:date-range="dateRange"
      :last-updated="lastUpdated"
      :is-data-stale="isDataStale"
      @refresh="refreshCurrentTab"
    />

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
  import type { OuterTabName } from '@/types/cattle-global'
  import { isDataStale as checkStale } from '@/utils/cattle-global/formatters'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import DashboardForTab from './components/dashboard/DashboardForTab.vue'
  import CattleGlobalHeader from './components/header/CattleGlobalHeader.vue'
  import { outerTabs } from './config/tabs'
  // 副作用 import：触发 registerDashboardLoader 把 9 个 tab 的 loader 注册到 store
  import './components/dashboard/dashboard-loaders'

  const cattleStore = useCattleGlobalStore()

  // ── 响应式状态 ──

  const activeTab = ref<OuterTabName>('brazil')
  // 时间戳直接从 store 读（per-tab 缓存独立）
  const lastUpdated = computed(() => cattleStore.dashboardTimestamp[activeTab.value] ?? null)

  // ── 全局日期范围 ──

  /** 日期选择器的值（YYYY-MM 格式） */
  const DEFAULT_START = dayjs().subtract(3, 'year').startOf('month').format('YYYY-MM')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

  const dateRange = ref<[string, string] | null>(null)

  /** 初始化日期范围：从 store 恢复，否则默认最近3年 */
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

  // ── 响应 v-model 变化 ──
  // activeTab 由 CattleGlobalHeader 通过 v-model:active-tab 驱动
  // 监听 activeTab 变化以触发 store.loadTabData（不重复设置 ref）
  let lastActiveTab = activeTab.value
  watch(activeTab, (newVal) => {
    if (newVal === lastActiveTab) return
    lastActiveTab = newVal
    cattleStore.loadTabData(newVal)
  })

  // dateRange 由 CattleGlobalHeader 通过 v-model:date-range 驱动
  // 监听 dateRange 变化以同步到 store
  watch(dateRange, (newVal) => {
    onDateRangeChange(newVal)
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
</style>

<style lang="scss">
  // ── 日期选择器弹窗：贴近右边缘，避免遮挡内容 ──
  .cgv2-date-popper {
    // 不做强制偏移，由 ElDatePicker 根据视口自动计算
    // 保留此 class 以便后续定制
  }
</style>
