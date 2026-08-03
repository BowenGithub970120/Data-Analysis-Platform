<template>
  <div class="macro-analysis-page">
    <div class="macro-tabs-header">
      <ElTabs v-model="activeTab" type="card" class="macro-main-tabs" @tab-change="onTabChange">
        <ElTabPane label="国内市场分析" name="cpi" />
        <ElTabPane label="海外市场分析" name="beef-market" />
        <ElTabPane label="进口数据分析" name="beef-import" />
        <ElTabPane label="进口牛肉分析" name="imported-beef" />
      </ElTabs>
      <div class="macro-date-range">
        <span class="macro-date-range__label">数据周期：</span>
        <ElDatePicker
          v-model="dateRange"
          type="monthrange"
          range-separator="至"
          start-placeholder="开始月份"
          end-placeholder="结束月份"
          format="YYYY-MM"
          value-format="YYYY-MM"
          :clearable="true"
          :disabled-date="disabledDate"
          size="small"
          style="width: 240px"
          @change="onDateRangeChange"
        />
      </div>
    </div>

    <!-- 国内市场分析 Tab — 默认可见，保持已激活 tabs 的 DOM -->
    <Suspense>
      <div v-show="activeTab === 'cpi'" class="macro-data-area">
        <!-- CPI 导出工具栏 -->
        <div v-if="cpiTabReady" class="beef-import-toolbar">
          <span class="beef-import-toolbar-title">国内市场分析</span>
          <ElDropdown trigger="click" @command="handleCpiExport">
            <AuthButton type="primary" size="small" action="export">
              <i class="ri:download-line" style="margin-right: 4px" />导出<ElIcon
                class="el-icon--right"
                ><ArrowDown
              /></ElIcon>
            </AuthButton>
            <template #dropdown>
              <ElDropdownMenu>
                <ElDropdownItem command="image"
                  ><i class="ri:image-line" style="margin-right: 6px" />导出图片</ElDropdownItem
                >
                <ElDropdownItem command="pdf"
                  ><i class="ri:file-pdf-2-line" style="margin-right: 6px" />导出PDF</ElDropdownItem
                >
              </ElDropdownMenu>
            </template>
          </ElDropdown>
        </div>
        <template v-if="cpiTabReady">
          <MacroOverviewTab v-if="cpiTabMounted" ref="macroOverviewRef" />
          <div class="domestic-kline-section">
            <BeefImportKlineChart v-if="cpiTabMounted" ref="klineChartRef" />
          </div>
          <div class="domestic-chart-section">
            <SyncedChartRow
              v-if="cpiTabMounted"
              ref="syncedRowRef"
              :left-option="wholesalePriceOption"
              :minerva-option="minervaOption"
              :minerva-config="minervaConfig"
              :refresh-loading="minervaRefreshLoading"
              :import-loading="minervaImportLoading"
              @save-config="onMinervaSaveConfig"
              @refresh="onMinervaRefresh"
              @import="onMinervaImport"
            />
          </div>
          <div class="domestic-compare-section">
            <ElCard shadow="never" class="chart-card">
              <ChartTableCard
                v-if="cpiTabMounted"
                :option="beefPorkComparisonOption"
                :height="360"
              />
            </ElCard>
          </div>
        </template>
        <div v-else class="macro-skeleton">
          <ElSkeleton :rows="8" animated />
        </div>
      </div>
      <template #fallback>
        <div class="macro-skeleton">
          <ElSkeleton :rows="8" animated />
        </div>
      </template>
    </Suspense>

    <!-- 海外市场分析 Tab — 首次激活后才加载 -->
    <div v-show="activeTab === 'beef-market'" class="macro-data-area">
      <template v-if="beefMarketTabReady">
        <BeefMarketTab v-if="beefMarketTabMounted" />
      </template>
      <div v-else class="macro-skeleton">
        <ElSkeleton :rows="8" animated />
      </div>
    </div>

    <!-- 牛肉进口 Tab — 首次激活后才加载 -->
    <div v-show="activeTab === 'beef-import'" class="macro-data-area">
      <template v-if="beefImportTabReady">
        <BeefImportTab v-if="beefImportTabMounted" />
      </template>
      <div v-else class="macro-skeleton">
        <ElSkeleton :rows="8" animated />
      </div>
    </div>

    <!-- 进口牛肉分析 Tab — 首次激活后才加载 -->
    <div v-show="activeTab === 'imported-beef'" class="macro-data-area">
      <template v-if="importedBeefTabReady">
        <ImportedBeefTab v-if="importedBeefTabMounted" />
      </template>
      <div v-else class="macro-skeleton">
        <ElSkeleton :rows="8" animated />
      </div>
    </div>

    <!-- CPI 设置面板 -->
    <MacroSettingsPanel
      v-if="cpiTabMounted"
      :visible="cpiStore.settingsPanelVisible"
      @update:visible="(val: boolean) => (cpiStore.settingsPanelVisible = val)"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted, shallowRef, nextTick, defineAsyncComponent, watch } from 'vue'
  import { useRoute } from 'vue-router'
  import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
  import { useMacroAnalysis } from './composables/useMacroAnalysis'
  import type { EChartsCoreOption } from 'echarts'
  import dayjs from 'dayjs'
  import html2canvas from 'html2canvas'
  import { ElMessage } from '@/utils/element'
  import { ArrowDown } from '@element-plus/icons-vue'
  import AuthButton from '@/components/AuthButton.vue'

  import type { TabPaneName } from 'element-plus'

  // ═══ 异步组件：首次渲染才加载 JS chunk ═══
  const MacroOverviewTab = defineAsyncComponent(() => import('./components/MacroOverviewTab.vue'))
  const MacroSettingsPanel = defineAsyncComponent(
    () => import('./components/MacroSettingsPanel.vue')
  )
  const BeefImportKlineChart = defineAsyncComponent(
    () => import('./components/BeefImportKlineChart.vue')
  )
  const BeefSetArbitrageChart = defineAsyncComponent(
    () => import('./components/BeefSetArbitrageChart.vue')
  )
  const SyncedChartRow = defineAsyncComponent(() => import('./components/SyncedChartRow.vue'))
  const ChartTableCard = defineAsyncComponent(() => import('./components/ChartTableCard.vue'))

  // 以下两个 tab 及其 composable 在首次激活时才加载
  const BeefMarketTab = defineAsyncComponent(() => import('./components/BeefMarketTab.vue'))
  const BeefImportTab = defineAsyncComponent(() => import('./components/BeefImportTab.vue'))
  const ImportedBeefTab = defineAsyncComponent(() => import('./components/ImportedBeefTab.vue'))

  defineOptions({ name: 'MacroAnalysis' })

  const route = useRoute()
  const cpiStore = useMacroAnalysisStore()
  const { checkStatusOnMount } = useMacroAnalysis()

  // ═══ CPI Tab 状态（默认激活） ═══
  const cpiTabReady = ref(false)
  const cpiTabMounted = ref(false)

  // 批发价格走势 / Minerva — 懒初始化的 composable 引用
  const beefMarket = shallowRef<any>(null)
  const minervaIndex = shallowRef<any>(null)
  const syncedRowRef = ref<any>(null)
  const macroOverviewRef = ref<any>(null)
  const klineChartRef = ref<any>(null)

  // 模板用的 computed 代理（避免模板中 null 检查）
  const wholesalePriceOption = ref<EChartsCoreOption>({})
  const beefPorkComparisonOption = ref<EChartsCoreOption>({})
  const minervaOption = ref<any>(null)
  const minervaConfig = ref<any>({})
  const minervaRefreshLoading = ref(false)
  const minervaImportLoading = ref(false)

  // ═══ 其他 Tab 状态 ═══
  const beefMarketTabReady = ref(false)
  const beefMarketTabMounted = ref(false)
  const beefImportTabReady = ref(false)
  const beefImportTabMounted = ref(false)
  const importedBeefTabReady = ref(false)
  const importedBeefTabMounted = ref(false)

  // ── Minerva 事件处理 ──
  async function onMinervaSaveConfig(path: string) {
    if (!minervaIndex.value) return
    const res = await minervaIndex.value.saveConfig(path)
    if (syncedRowRef.value) {
      syncedRowRef.value.showMessage(
        res.success ? '路径已保存' : `保存失败: ${res.error}`,
        res.success ? 'success' : 'error'
      )
    }
  }

  async function onMinervaRefresh() {
    if (!minervaIndex.value) return
    const res = await minervaIndex.value.doRefresh()
    if (syncedRowRef.value) {
      syncedRowRef.value.showMessage(
        res.success ? `刷新成功，已导入 ${res.rowCount} 条数据` : `刷新失败: ${res.error}`,
        res.success ? 'success' : 'error'
      )
    }
  }

  async function onMinervaImport(file: File) {
    if (!minervaIndex.value) return
    const res = await minervaIndex.value.doImport(file)
    if (syncedRowRef.value) {
      syncedRowRef.value.showMessage(
        res.success ? `导入成功，共 ${res.rowCount} 条数据` : `导入失败: ${res.error}`,
        res.success ? 'success' : 'error'
      )
    }
  }

  const activeTab = ref('cpi')

  // ── 全局日期范围控制 ──
  const DEFAULT_START = dayjs().subtract(1, 'year').startOf('month').format('YYYY-MM-DD')
  const DEFAULT_END = dayjs().endOf('month').format('YYYY-MM-DD')
  const dateRange = ref<[string, string] | null>(null)

  // 初始化日期
  if (cpiStore.displayDateStart && cpiStore.displayDateEnd) {
    // 兼容旧的 YYYY-MM-DD 格式，转换为 YYYY-MM 用于 monthrange 显示
    dateRange.value = [
      dayjs(cpiStore.displayDateStart).format('YYYY-MM'),
      dayjs(cpiStore.displayDateEnd).format('YYYY-MM')
    ]
  } else {
    const start = dayjs(DEFAULT_START).format('YYYY-MM')
    const end = dayjs(DEFAULT_END).format('YYYY-MM')
    dateRange.value = [start, end]
    cpiStore.displayDateStart = DEFAULT_START
    cpiStore.displayDateEnd = DEFAULT_END
  }

  function disabledDate(date: Date): boolean {
    return date > new Date()
  }

  function onDateRangeChange(val: [string, string] | null) {
    if (val && val.length === 2) {
      cpiStore.displayDateStart = dayjs(val[0]).startOf('month').format('YYYY-MM-DD')
      cpiStore.displayDateEnd = dayjs(val[1]).endOf('month').format('YYYY-MM-DD')
    } else {
      cpiStore.displayDateStart = null
      cpiStore.displayDateEnd = null
    }
  }

  // ═══ 核心优化：按需懒加载 Tab ═══
  const loadedTabs = new Set<string>()

  async function initCpiTab() {
    if (loadedTabs.has('cpi')) return
    loadedTabs.add('cpi')

    try {
      // 按需动态导入 composable（不进首屏 chunk）
      const [{ useBeefMarketAnalysis }, { useMinervaPriceIndex }] = await Promise.all([
        import('./composables/useBeefMarketAnalysis'),
        import('./composables/useMinervaPriceIndex')
      ])

      const bm = useBeefMarketAnalysis()
      const mv = useMinervaPriceIndex()

      beefMarket.value = bm
      minervaIndex.value = mv

      // 桥接模板绑定
      watch(
        () => bm.wholesalePriceOption.value,
        (v) => {
          wholesalePriceOption.value = v
        },
        { immediate: true }
      )
      watch(
        () => bm.beefPorkComparisonOption.value,
        (v) => {
          beefPorkComparisonOption.value = v
        },
        { immediate: true }
      )
      watch(
        () => mv.chartOption.value,
        (v) => {
          minervaOption.value = v
        },
        { immediate: true }
      )
      watch(
        () => mv.config.value,
        (v) => {
          minervaConfig.value = v
        },
        { immediate: true }
      )
      watch(
        () => mv.refreshLoading.value,
        (v) => {
          minervaRefreshLoading.value = v
        },
        { immediate: true }
      )
      watch(
        () => mv.importLoading.value,
        (v) => {
          minervaImportLoading.value = v
        },
        { immediate: true }
      )

      // 启动数据加载
      bm.init()
      mv.init()

      cpiTabReady.value = true
      await nextTick()
      cpiTabMounted.value = true
    } catch (e) {
      console.error('[MacroAnalysis] CPI tab 初始化失败:', e)
      cpiTabReady.value = true // 避免永久 loading
    }
  }

  async function initBeefMarketTab() {
    if (loadedTabs.has('beef-market')) return
    loadedTabs.add('beef-market')
    beefMarketTabReady.value = true
    await nextTick()
    beefMarketTabMounted.value = true
  }

  async function initBeefImportTab() {
    if (loadedTabs.has('beef-import')) return
    loadedTabs.add('beef-import')
    beefImportTabReady.value = true
    await nextTick()
    beefImportTabMounted.value = true
  }

  async function initImportedBeefTab() {
    if (loadedTabs.has('imported-beef')) return
    loadedTabs.add('imported-beef')
    importedBeefTabReady.value = true
    await nextTick()
    importedBeefTabMounted.value = true
  }

  async function handleCpiExport(command: string) {
    if (command === 'image') await exportCpiImage()
    if (command === 'pdf') await exportCpiPdf()
  }

  async function captureCpiContainer(): Promise<HTMLCanvasElement | null> {
    const el = document.querySelector('.macro-data-area') as HTMLElement
    if (!el) return null

    // 临时隐藏不需要导出的元素
    const ignored = el.querySelectorAll('[data-export-ignore]')
    ignored.forEach((elem) => ((elem as HTMLElement).style.display = 'none'))

    try {
      const canvas = await html2canvas(el, {
        scale: 2,
        useCORS: true,
        backgroundColor: '#ffffff',
        logging: false
      })
      return canvas
    } finally {
      ignored.forEach((elem) => ((elem as HTMLElement).style.display = ''))
    }
  }

  async function exportCpiImage() {
    try {
      const canvas = await captureCpiContainer()
      if (!canvas) {
        ElMessage.warning('暂无图表数据可导出')
        return
      }
      const link = document.createElement('a')
      link.download = `国内市场分析_${dayjs().format('YYYYMMDD_HHmmss')}.png`
      link.href = canvas.toDataURL('image/png')
      link.click()
      ElMessage.success('图片导出成功')
    } catch (error: unknown) {
      console.error('[index->exportCpiImage] error:', error)
      ElMessage.error('图片导出失败')
    }
  }

  async function exportCpiPdf() {
    try {
      const canvas = await captureCpiContainer()
      if (!canvas) {
        ElMessage.warning('暂无图表数据可导出')
        return
      }

      const { jsPDF } = await import('jspdf')

      // A4 横向
      const pdfWidth = 297
      const pdfHeight = 210
      const margin = 5
      const imgRatio = canvas.height / canvas.width
      const usableWidth = pdfWidth - margin * 2
      const imgHeightInPdf = usableWidth * imgRatio

      const doc = new jsPDF('landscape', 'mm', 'a4')
      let remainingHeight = imgHeightInPdf
      let srcY = 0
      let page = 0

      while (remainingHeight > 0) {
        if (page > 0) doc.addPage()
        const pageContentHeight = pdfHeight - margin * 2
        const sliceHeight = Math.min(remainingHeight, pageContentHeight)
        const srcH = (sliceHeight / imgHeightInPdf) * canvas.height

        const sliceCanvas = document.createElement('canvas')
        sliceCanvas.width = canvas.width
        sliceCanvas.height = Math.ceil(srcH)
        const ctx = sliceCanvas.getContext('2d')!
        ctx.drawImage(canvas, 0, srcY, canvas.width, srcH, 0, 0, canvas.width, srcH)

        doc.addImage(
          sliceCanvas.toDataURL('image/jpeg', 0.92),
          'JPEG',
          margin,
          margin,
          usableWidth,
          sliceHeight
        )
        srcY += srcH
        remainingHeight -= sliceHeight
        page++
      }

      doc.save(`国内市场分析_${dayjs().format('YYYYMMDD_HHmmss')}.pdf`)
      ElMessage.success('PDF导出成功')
    } catch (error: unknown) {
      console.error('[index->exportCpiPdf] error:', error)
      ElMessage.error('PDF导出失败')
    }
  }

  function onTabChange(name: TabPaneName) {
    if (name === 'cpi') initCpiTab()
    else if (name === 'beef-market') initBeefMarketTab()
    else if (name === 'beef-import') initBeefImportTab()
    else if (name === 'imported-beef') initImportedBeefTab()
  }

  // ═══ 页面挂载：仅检查状态（不拉数据），首 Tab 由 tab-change 触发 ═══
  // 支持从大屏 / 外部链接通过 ?tab=xxx 直接跳转到指定 Tab
  const VALID_TABS = ['cpi', 'beef-market', 'beef-import', 'imported-beef']

  onMounted(async () => {
    await checkStatusOnMount()
    const queryTab = route.query.tab as string | undefined
    if (queryTab && VALID_TABS.includes(queryTab)) {
      activeTab.value = queryTab
      onTabChange(queryTab as TabPaneName)
    } else {
      // 首屏激活 CPI Tab
      initCpiTab()
    }
  })
</script>

<style lang="scss">
  @use './styles/macro-theme';
  @use './styles/macro-responsive';

  .macro-tabs-header {
    display: flex;
    align-items: center;
    padding: 0 16px;
    margin-bottom: 16px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);

    .macro-main-tabs {
      flex: 1;

      :deep(.el-tabs__header) {
        margin-bottom: 0;
        border-bottom: none;
      }

      :deep(.el-tabs__nav-wrap::after) {
        display: none;
      }
    }

    .macro-date-range {
      display: flex;
      flex-shrink: 0;
      gap: 6px;
      align-items: center;
      margin-left: 12px;

      &__label {
        font-size: 13px;
        color: var(--text-muted);
        white-space: nowrap;
      }
    }
  }

  .macro-skeleton {
    padding: 24px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
  }

  .domestic-kline-section {
    margin-top: 16px;
  }

  .domestic-chart-section {
    margin-top: 16px;
  }

  .domestic-compare-section {
    margin-top: 16px;
  }

  // ── 外层卡片包裹（与 SyncedChartRow 视觉统一） ──
  .chart-card {
    border-radius: 12px;

    :deep(.el-card__body) {
      padding: 12px;
    }
  }

  // CPI tab 导出工具栏（与 BeefImportTab 共用样式）
  .beef-import-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    margin-bottom: 16px;
    background: var(--default-box-color);
    border: 1px solid var(--el-border-color-lighter, var(--default-border));
    border-radius: var(--radius-lg);

    &-title {
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary, #303133);
    }
  }
</style>
