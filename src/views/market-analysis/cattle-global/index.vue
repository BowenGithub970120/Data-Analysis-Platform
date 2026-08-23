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
      <AuthButton
        v-if="activeTab === TAB_KEYS.SHIPPING"
        :icon="Upload"
        :loading="isUploading"
        size="small"
        type="default"
        class="cgv2-init-btn"
        action="update"
        @click="handleUploadExcel"
      >
        上传 Excel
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
  import { useRoute } from 'vue-router'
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

  const route = useRoute()
  const cattleStore = useCattleGlobalStore()

  // 支持从大屏 / 外部链接通过 ?tab=xxx 直接跳转到指定 Tab
  function resolveInitialTab(): OuterTabName {
    const queryTab = route.query.tab as string | undefined
    if (queryTab) {
      const validTab = outerTabs.find((t) => t.name === queryTab)
      if (validTab) return validTab.name as OuterTabName
    }
    return TAB_KEYS.BRAZIL
  }

  const activeTab = ref<OuterTabName>(resolveInitialTab())
  const lastUpdated = computed(() => cattleStore.dashboardTimestamp[activeTab.value] ?? null)

  const DEFAULT_START = dayjs().subtract(5, 'year').startOf('month').format('YYYY-MM')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM')

  const dateRange = ref<[string, string] | null>(null)

  function initDateRange(): void {
    const currentMonthEnd = dayjs().endOf('month').format('YYYY-MM-DD')
    const currentMonthEndFull = dayjs(currentMonthEnd).endOf('month').format('YYYY-MM-DD')

    if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
      // 如果 localStorage 恢复的 displayDateEnd 早于当前月末，自动刷新为当前月末
      // 防止过期缓存导致 filterByDateRange 截断最新数据
      const restoredEnd = cattleStore.displayDateEnd
      if (restoredEnd < currentMonthEndFull) {
        cattleStore.displayDateEnd = currentMonthEndFull
      }
      dateRange.value = [
        dayjs(cattleStore.displayDateStart).format('YYYY-MM'),
        dayjs(cattleStore.displayDateEnd).format('YYYY-MM')
      ]
    } else {
      dateRange.value = [DEFAULT_START, DEFAULT_END]
      cattleStore.displayDateStart = dayjs(DEFAULT_START).startOf('month').format('YYYY-MM-DD')
      cattleStore.displayDateEnd = currentMonthEndFull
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
  const isUploading = ref(false)
  const fileInput = ref<HTMLInputElement | null>(null)

  async function handleInitShipping(): Promise<void> {
    isInitializing.value = true
    try {
      const { initShippingData } = await import('@/api/market/shipping')
      await initShippingData()
      ElMessage.success('海运数据更新成功')
      await refreshCurrentTab()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } catch (error: any) {
      const msg = error?.message || '海运数据更新失败'
      ElMessage.error(msg)
    } finally {
      isInitializing.value = false
    }
  }

  function handleUploadExcel(): void {
    // 创建隐藏的 file input 触发文件选择
    if (!fileInput.value) {
      const input = document.createElement('input')
      input.type = 'file'
      input.accept = '.xlsx,.xls'
      input.style.display = 'none'
      input.addEventListener('change', onFileSelected)
      document.body.appendChild(input)
      fileInput.value = input
    }
    fileInput.value.click()
  }

  async function onFileSelected(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return

    isUploading.value = true
    try {
      const { uploadShippingExcel } = await import('@/api/market/shipping')
      const result = await uploadShippingExcel(file)
      if (result.success) {
        ElMessage.success(
          `上传成功：航线 ${result.routesCreated} 条，运价 ${result.recordsInserted} 条，期货 ${result.scfisInserted} 条`
        )
        await refreshCurrentTab()
      } else {
        ElMessage.error(result.errors?.join('; ') || '上传失败')
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } catch (error: any) {
      const msg = error?.message || 'Excel 上传失败'
      ElMessage.error(msg)
    } finally {
      isUploading.value = false
      // 重置 input，允许重复上传同一文件
      input.value = ''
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
</script>

<style scoped lang="scss">
  .cattle-global-v2 {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-height: 100vh;
    padding: 16px;
    background: var(--bg-secondary, #f5f7fa);

    /* 新增：背景外扩覆盖 shell 透明 padding 区域（12-32px），
       避免内容结束后/四周露出外层白底；box-shadow 不影响布局尺寸 */
    box-shadow: 0 0 0 100vmax var(--bg-secondary, #f5f7fa);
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
