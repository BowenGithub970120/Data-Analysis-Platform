<template>
  <div class="macro-analysis-page">
    <MacroTabsHeader
      :active-tab="activeTab"
      :date-range="dateRange"
      @update:active-tab="onHeaderTabChange"
      @update:date-range="onHeaderDateRangeChange"
    >
      <!-- 导出操作：统一放到头部，按当前 tab 分发导出命令 -->
      <template #export-action>
        <ElDropdown trigger="click" @command="handleHeaderExport">
          <AuthButton type="primary" size="small" action="export" :disabled="currentExportDisabled">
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
      </template>
    </MacroTabsHeader>

    <!-- 国内市场分析 Tab — 默认可见，保持已激活 tabs 的 DOM -->
    <Suspense>
      <div v-show="activeTab === 'cpi'" class="macro-data-area">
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
          <!-- 进口牛肉 vs 猪肉（左） + 牛肉 vs 猪肉（右）并列 -->
          <div class="domestic-compare-section">
            <div class="domestic-compare-row">
              <div class="domestic-compare-cell">
                <ElCard shadow="never" class="chart-card">
                  <ChartTableCard
                    v-if="cpiTabMounted"
                    :option="importedBeefPorkComparisonOption"
                    :height="360"
                  />
                </ElCard>
              </div>
              <div class="domestic-compare-cell">
                <ElCard shadow="never" class="chart-card">
                  <ChartTableCard
                    v-if="cpiTabMounted"
                    :option="beefPorkComparisonOption"
                    :height="360"
                  />
                </ElCard>
              </div>
            </div>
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
        <BeefMarketTab v-if="beefMarketTabMounted" ref="beefMarketTabRef" />
      </template>
      <div v-else class="macro-skeleton">
        <ElSkeleton :rows="8" animated />
      </div>
    </div>

    <!-- 牛肉进口 Tab — 首次激活后才加载 -->
    <div v-show="activeTab === 'beef-import'" class="macro-data-area">
      <template v-if="beefImportTabReady">
        <BeefImportTab v-if="beefImportTabMounted" ref="beefImportTabRef" />
      </template>
      <div v-else class="macro-skeleton">
        <ElSkeleton :rows="8" animated />
      </div>
    </div>

    <!-- 进口牛肉分析 Tab — 首次激活后才加载 -->
    <div v-show="activeTab === 'imported-beef'" class="macro-data-area">
      <template v-if="importedBeefTabReady">
        <ImportedBeefTab v-if="importedBeefTabMounted" ref="importedBeefTabRef" />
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
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, computed, onMounted, shallowRef, nextTick, defineAsyncComponent, watch } from 'vue'
  import { useRoute } from 'vue-router'
  import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
  import { useMacroAnalysis } from './composables/useMacroAnalysis'
  import type { EChartsCoreOption } from 'echarts'
  import dayjs from 'dayjs'
  import html2canvas from 'html2canvas'
  import { ElMessage } from '@/utils/element'
  import { ArrowDown } from '@element-plus/icons-vue'
  import AuthButton from '@/components/AuthButton.vue'
  import MacroTabsHeader from './components/MacroTabsHeader.vue'

  import type { TabPaneName } from 'element-plus'

  // ═══ 异步组件：首次渲染才加载 JS chunk ═══
  const MacroOverviewTab = defineAsyncComponent(() => import('./components/MacroOverviewTab.vue'))
  const MacroSettingsPanel = defineAsyncComponent(
    () => import('./components/MacroSettingsPanel.vue')
  )
  const BeefImportKlineChart = defineAsyncComponent(
    () => import('./components/BeefImportKlineChart.vue')
  )
  const SyncedChartRow = defineAsyncComponent(() => import('./components/SyncedChartRow.vue'))
  const ChartTableCard = defineAsyncComponent(
    () => import('@/views/market-analysis/_shared/chart-kit/ChartTableCard.vue')
  )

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
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const beefMarket = shallowRef<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const minervaIndex = shallowRef<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const syncedRowRef = ref<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const macroOverviewRef = ref<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const klineChartRef = ref<any>(null)

  // 模板用的 computed 代理（避免模板中 null 检查）
  const wholesalePriceOption = ref<EChartsCoreOption>({})
  const beefPorkComparisonOption = ref<EChartsCoreOption>({})
  const importedBeefPorkComparisonOption = ref<EChartsCoreOption>({})
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const minervaOption = ref<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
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

  // 头部导出按钮按 tab 分发的组件 ref（组件通过 defineExpose 暴露 handleExport / exportReady）
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const beefMarketTabRef = ref<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const beefImportTabRef = ref<any>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const importedBeefTabRef = ref<any>(null)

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

  function onDateRangeChange(val: [string, string] | null) {
    if (val && val.length === 2) {
      cpiStore.displayDateStart = dayjs(val[0]).startOf('month').format('YYYY-MM-DD')
      cpiStore.displayDateEnd = dayjs(val[1]).endOf('month').format('YYYY-MM-DD')
    } else {
      cpiStore.displayDateStart = null
      cpiStore.displayDateEnd = null
    }
  }

  // ── 头部组件事件桥接 ──
  function onHeaderTabChange(val: string): void {
    activeTab.value = val
    onTabChange(val as TabPaneName)
  }

  function onHeaderDateRangeChange(val: [string, string] | null): void {
    dateRange.value = val
    onDateRangeChange(val)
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
        () => bm.importedBeefPorkComparisonOption.value,
        (v) => {
          importedBeefPorkComparisonOption.value = v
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

  // ═══ 头部导出按钮：按当前 tab 分发导出命令 ═══
  function handleHeaderExport(command: string) {
    if (activeTab.value === 'cpi') return handleCpiExport(command)
    if (activeTab.value === 'beef-market') return beefMarketTabRef.value?.handleExport(command)
    if (activeTab.value === 'beef-import') return beefImportTabRef.value?.handleExport(command)
    if (activeTab.value === 'imported-beef') return importedBeefTabRef.value?.handleExport(command)
  }

  // 导出按钮禁用态：ref.value 为 null（tab 未挂载）时 ?.exportReady 得 undefined → !undefined = true 禁用，行为正确
  const currentExportDisabled = computed<boolean>(() => {
    if (activeTab.value === 'cpi') return !cpiTabReady.value
    if (activeTab.value === 'beef-market') return !beefMarketTabRef.value?.exportReady
    if (activeTab.value === 'beef-import') return !beefImportTabRef.value?.exportReady
    return false
  })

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
        backgroundColor: getCssVar('--default-box-color') || '#ffffff',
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

  // ── 两张对比图并列（左：进口牛肉，右：牛肉） ──
  .domestic-compare-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    align-items: stretch;

    @media (width <= 900px) {
      grid-template-columns: 1fr;
    }
  }

  .domestic-compare-cell {
    min-width: 0;
  }

  // ── 外层卡片包裹（与 SyncedChartRow 视觉统一） ──
  .chart-card {
    border-radius: 12px;

    :deep(.el-card__body) {
      padding: 12px;
    }
  }
</style>
