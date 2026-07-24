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

    <!-- 页面标题：当前选中的区域 + 导出按钮 -->
    <div ref="exportRef" class="cgv2-page-title">
      <div class="cgv2-page-title__left">
        <h2 class="cgv2-page-title__text">{{ activeTabLabel }}</h2>
        <span v-if="isCountryTab" class="cgv2-page-title__meta">国家 / 地区概览</span>
        <span v-else-if="activeTab === TAB_KEYS.CLIMATE" class="cgv2-page-title__meta"
          >气候与 ENSO 指标</span
        >
      </div>
      <AuthButton
        v-if="activeTab === TAB_KEYS.SHIPPING"
        :icon="Upload"
        :loading="isInitializing"
        size="small"
        type="default"
        class="cgv2-init-btn"
        action="update"
        @click="handleInitShipping"
      >
        更新数据
      </AuthButton>
      <el-dropdown
        trigger="click"
        :disabled="isExporting"
        class="cgv2-export-dropdown"
        @command="handleExportCommand"
      >
        <AuthButton
          :icon="Download"
          :loading="isExporting"
          size="default"
          type="default"
          action="export"
        >
          {{ isExporting ? '导出中...' : '导出' }}
        </AuthButton>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="png">
              <el-icon class="cgv2-export-icon"><PictureFilled /></el-icon>
              导出为 PNG
            </el-dropdown-item>
            <el-dropdown-item command="pdf">
              <el-icon class="cgv2-export-icon"><Document /></el-icon>
              导出为 PDF
            </el-dropdown-item>
            <el-dropdown-item command="html">
              <el-icon class="cgv2-export-icon"><Memo /></el-icon>
              导出为 HTML
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>

    <!-- 数据区域：统一由 DashboardForTab 路由 -->
    <div class="cgv2-data-area">
      <DashboardForTab :tab="activeTab" />
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CattleGlobalChartsOverview' })

  import { ref, computed, onMounted, watch } from 'vue'
  import dayjs from 'dayjs'
  import { Download, Upload, PictureFilled, Document, Memo } from '@element-plus/icons-vue'
  import { ElMessage } from 'element-plus'
  import type { OuterTabName } from '@/types/cattle-global'
  import { isDataStale as checkStale } from '@/utils/cattle-global/formatters'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import DashboardForTab from './components/dashboard/DashboardForTab.vue'
  import CattleGlobalHeader from './components/header/CattleGlobalHeader.vue'
  import AuthButton from '@/components/AuthButton.vue'
  import { outerTabs } from './config/tabs'
  import { TAB_KEYS } from './constants'
  import './components/dashboard/dashboard-loaders'
  import { useExport } from './composables/use-export'

  const cattleStore = useCattleGlobalStore()

  const activeTab = ref<OuterTabName>(TAB_KEYS.BRAZIL)
  const lastUpdated = computed(() => cattleStore.dashboardTimestamp[activeTab.value] ?? null)

  const DEFAULT_START = dayjs().subtract(3, 'year').startOf('month').format('YYYY-MM')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

  const dateRange = ref<[string, string] | null>(null)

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

  /** 从已加载的 tab 数据中提取实际日期范围并更新 dateRange */
  const _isSyncingDateRange = ref(false)

  function syncDateRangeFromData(): void {
    _isSyncingDateRange.value = true
    const data = cattleStore.dashboardData[activeTab.value] as Record<string, any> | undefined
    if (!data) {
      _isSyncingDateRange.value = false
      return
    }

    // 尝试从通用数据结构中提取日期范围
    let minDate: string | null = null
    let maxDate: string | null = null

    // ── 海运Tab特殊处理：从 sections 中提取各 series 的日期 ──
    if (activeTab.value === TAB_KEYS.SHIPPING && data?.sections) {
      const sections = data.sections as Record<
        string,
        { series?: Array<{ data?: Array<{ date: string }> }> }
      >
      for (const secKey of Object.keys(sections)) {
        const sec = sections[secKey]
        if (!sec?.series) continue
        for (const s of sec.series) {
          if (!s?.data?.length) continue
          for (const pt of s.data) {
            const d = pt?.date
            if (!d) continue
            if (!minDate || d < minDate) minDate = d
            if (!maxDate || d > maxDate) maxDate = d
          }
        }
      }
    }

    // 遍历 overview.priceTrend 等常见日期字段（非海运Tab）
    if (!minDate) {
      const dateFields = [data?.overview?.priceTrend, data?.price?.prices, data?.production?.area]
      for (const arr of dateFields) {
        if (!Array.isArray(arr) || arr.length === 0) continue
        for (const item of arr) {
          const d = item?.date || item?.report_date || item?.year
          if (!d) continue
          const dateStr = typeof d === 'number' ? String(d) : d
          if (!minDate || dateStr < minDate) minDate = dateStr
          if (!maxDate || dateStr > maxDate) maxDate = dateStr
        }
      }
    }

    if (minDate && maxDate) {
      // 将提取的日期格式化为 YYYY-MM
      const fmtMin = dayjs(minDate).startOf('month').format('YYYY-MM')
      const fmtMax = dayjs(maxDate).endOf('month').format('YYYY-MM')
      const current = dateRange.value
      if (!current || current[0] !== fmtMin || current[1] !== fmtMax) {
        dateRange.value = [fmtMin, fmtMax]
        // 同步到 store（跳过 watch 的 force reload，因为数据刚加载完）
        cattleStore.displayDateStart = dayjs(fmtMin).startOf('month').format('YYYY-MM-DD')
        cattleStore.displayDateEnd = dayjs(fmtMax).endOf('month').format('YYYY-MM-DD')
        _isSyncingDateRange.value = false
      }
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

  watch(
    () => [cattleStore.displayDateStart, cattleStore.displayDateEnd],
    () => {
      if (_isSyncingDateRange.value) return
      cattleStore.loadTabData(activeTab.value, { force: true })
    }
  )

  const activeTabLabel = computed(() => {
    const tab = outerTabs.find((t) => t.name === activeTab.value)
    return tab?.label ?? activeTab.value
  })

  const isCountryTab = computed<boolean>(() => {
    const tabConfig = outerTabs.find((t) => t.name === activeTab.value)
    return tabConfig !== undefined && tabConfig.countryId !== null
  })

  const isDataStale = computed(() => checkStale(lastUpdated.value, 1))

  function refreshCurrentTab(): void {
    cattleStore.loadTabData(activeTab.value, { force: true })
  }

  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  // 导出功能（已抽取到 composables/use-export.ts）
  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const exportRef = ref<HTMLElement | null>(null)
  const { isExporting, handleExportCommand } = useExport(exportRef, () => activeTabLabel.value)

  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  // 海运数据初始化（一键入库）
  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const isInitializing = ref(false)

  async function handleInitShipping(): Promise<void> {
    isInitializing.value = true
    try {
      const { initShippingData } = await import('@/api/market/shipping')
      await initShippingData()
      ElMessage.success('海运数据更新成功')
    } catch (error: any) {
      const msg = error?.message || '海运数据更新失败'
      ElMessage.error(msg)
    } finally {
      isInitializing.value = false
    }
  }

  // ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  onMounted(async () => {
    initDateRange()
    await cattleStore.loadTabData(activeTab.value)
  })

  let lastActiveTab = activeTab.value
  watch(activeTab, (newVal) => {
    if (newVal === lastActiveTab) return
    lastActiveTab = newVal
    cattleStore.loadTabData(newVal)
  })

  watch(dateRange, (newVal) => {
    onDateRangeChange(newVal)
  })

  // 数据加载后同步日期范围到选择器
  watch(
    () => cattleStore.dashboardData[activeTab.value],
    () => {
      syncDateRangeFromData()
    }
  )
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

  .cgv2-data-area {
    width: 100%;
  }

  .cgv2-page-title {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .cgv2-page-title__left {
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

  .cgv2-export-dropdown {
    flex-shrink: 0;
    margin-left: auto;
  }

  .cgv2-init-btn {
    flex-shrink: 0;
    margin-right: 8px;
  }

  .cgv2-export-icon {
    margin-right: 8px;
    font-size: 14px;
    color: var(--text-secondary, #606266);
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
  .cgv2-date-popper {
    // 保留占位
  }
</style>
