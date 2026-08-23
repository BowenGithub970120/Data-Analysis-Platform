/**
 * useBeefImportCharts — 牛肉进口数据图表 composable（编排入口）
 *
 * 数据获取流程：
 * 1. 调用 analyzeMarketInsightExcel() 获取数据库中所有已上传的 sheet 列表
 * 2. 按关键词（商务 / 汇易 / 海关总署）模糊匹配出目标 sheet 的真实名称
 * 3. 对每个匹配到的 sheet + 图表所需的 filters 调用 getMarketInsightHistoryTable 拉取 pivot 数据
 * 4. 各图表按自身维度独立获取数据（到港/装船分开、数量/金额/均价分开等）
 * 5. 商务部口径数据一次性拉取所有口径（当期值/当月值/下月预报/下期预报），切换口径不重新请求
 *
 * 图表完全继承 CPI 折线图的样式基准。
 */
import { ref, computed, onMounted, watch } from 'vue'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'

// Sub-modules
import type { SheetData } from './beef/types'
import {
  ARRIVAL_CALIBERS,
  SHIPMENT_CALIBERS,
  CALIBER_LABELS,
  CUSTOMS_HS8_PRODUCTS,
  CUSTOMS_HS46_CATEGORIES,
  CUSTOMS_TRADE_MODES,
  CUSTOMS_PROVINCES,
  PROVINCE_PRODUCT_OPTIONS,
  CUSTOMS_TOTAL_METRICS,
  discoverSheetNames,
  fetchSheetData,
  buildCustomsTasks,
  type FetchTask
} from './beef/chartDataFetch'

// Re-export for external consumers (BeefImportTab.vue)
export { CUSTOMS_HS8_PRODUCTS, CUSTOMS_HS46_CATEGORIES, CUSTOMS_TRADE_MODES, CUSTOMS_PROVINCES }
import { exportToExcel as doExport } from './beef/chartExporter'
import { useMofcomCharts, collectRegionNames as _collectRegionNames } from './beef/mofcomCharts'
import { useHuiyiChart } from './beef/huiyiChart'
import { useCustomsCharts } from './beef/customsCharts'

export function useBeefImportCharts() {
  // ---- 状态 ----
  const loading = ref(false)
  const error = ref<string | null>(null)
  const chartDataSheets = ref<Record<string, SheetData>>({})
  const exportReady = ref(false)
  const huiyiDimension = ref<'province' | 'country'>('province')
  const huiyiShowAll = ref(false)
  const huiyiTopN = ref(10)
  const arrivalCaliber = ref<string>('当期值')
  const shipmentCaliber = ref<string>('当期值')
  const multiArrivalRegion = ref<string>('合计')
  const multiShipmentRegion = ref<string>('合计')

  // ── 海关总署筛选项 ──
  const customsTotalMetric = ref<(typeof CUSTOMS_TOTAL_METRICS)[number]>('进口数量')
  const customsTradeModeProduct = ref<string>(CUSTOMS_HS8_PRODUCTS[0])
  const customsCategoryProducts = ref<string[]>([...CUSTOMS_HS46_CATEGORIES])
  const customsProvinceProduct = ref<string>('02012000')
  const customsProvinceMetric = ref<string>('进口数量')

  // product 切换时重置 metric
  watch(customsProvinceProduct, (newProduct) => {
    if (newProduct === '合计') return
    const option = PROVINCE_PRODUCT_OPTIONS.find((o) => o.value === newProduct)
    if (option && !option.metrics.includes(customsProvinceMetric.value)) {
      customsProvinceMetric.value = option.metrics[0]
    }
  })

  const matchedSheetNames = ref<{ mofcom: string; huiyi: string; customs: string }>({
    mofcom: '',
    huiyi: '',
    customs: ''
  })

  // ---- 数据获取 ----

  async function fetchAllData() {
    loading.value = true
    error.value = null

    try {
      const names = await discoverSheetNames()
      matchedSheetNames.value = names

      const tasks: FetchTask[] = []

      if (names.mofcom) {
        for (const caliber of ARRIVAL_CALIBERS) {
          const calValues =
            caliber === '当月值(当月预报)' ? ['当月值(当月预报)', '当月值'] : [caliber]
          tasks.push({
            key: `mofcom-arrival-${caliber}`,
            sheetName: names.mofcom,
            filters: {
              product_category: ['牛肉'],
              metric_name: ['到港数量'],
              caliber: calValues
            }
          })
        }
        for (const caliber of SHIPMENT_CALIBERS) {
          const calValues =
            caliber === '当月值(当月预报)' ? ['当月值(当月预报)', '当月值'] : [caliber]
          tasks.push({
            key: `mofcom-shipment-${caliber}`,
            sheetName: names.mofcom,
            filters: {
              product_category: ['牛肉'],
              metric_name: ['装船数量'],
              caliber: calValues
            }
          })
        }
      }

      if (names.huiyi) {
        tasks.push({
          key: 'huiyi-country',
          sheetName: names.huiyi,
          filters: { metric_name: ['进口数量'], region_scope: ['country'] }
        })
        tasks.push({
          key: 'huiyi-province',
          sheetName: names.huiyi,
          filters: { metric_name: ['进口数量'], region_scope: ['province'] }
        })
      }

      if (names.customs) {
        tasks.push(
          ...buildCustomsTasks(
            names.customs,
            customsTotalMetric.value,
            customsTradeModeProduct.value,
            customsCategoryProducts.value,
            customsProvinceProduct.value,
            customsProvinceMetric.value
          )
        )
      }

      const results = await Promise.all(
        tasks.map(async (task) => {
          const sheet = await fetchSheetData(task.sheetName, task.filters)
          return { key: task.key, sheet }
        })
      )

      const sheets: Record<string, SheetData> = {}
      results.forEach((r) => {
        if (r.sheet) sheets[r.key] = r.sheet
      })

      chartDataSheets.value = sheets
      exportReady.value = true

      if (Object.keys(sheets).length === 0) {
        error.value = '未能加载任何牛肉进口数据，请确认已上传 Excel 文件'
      }
    } catch (e: unknown) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      error.value = (e as any)?.message || '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  async function refetchCustoms() {
    loading.value = true
    try {
      if (!matchedSheetNames.value.customs) {
        matchedSheetNames.value = await discoverSheetNames()
      }
      const sheetName = matchedSheetNames.value.customs
      if (!sheetName) return

      const tasks = buildCustomsTasks(
        sheetName,
        customsTotalMetric.value,
        customsTradeModeProduct.value,
        customsCategoryProducts.value,
        customsProvinceProduct.value,
        customsProvinceMetric.value
      )
      const results = await Promise.all(
        tasks.map(async (task) => {
          const sheet = await fetchSheetData(task.sheetName, task.filters)
          return { key: task.key, sheet }
        })
      )

      const next: Record<string, SheetData> = { ...chartDataSheets.value }
      for (const r of results) {
        if (r.sheet) next[r.key] = r.sheet
        else delete next[r.key]
      }
      chartDataSheets.value = next
    } catch (e: unknown) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      error.value = (e as any)?.message || '海关总署数据重拉失败'
    } finally {
      loading.value = false
    }
  }

  // ---- 子 composable 实例化 ----

  const mofcom = useMofcomCharts(
    chartDataSheets,
    arrivalCaliber,
    shipmentCaliber,
    multiArrivalRegion,
    multiShipmentRegion
  )

  const huiyi = useHuiyiChart(chartDataSheets, huiyiDimension, huiyiShowAll, huiyiTopN)

  const customs = useCustomsCharts(
    chartDataSheets,
    customsTotalMetric,
    customsTradeModeProduct,
    customsProvinceProduct,
    customsProvinceMetric
  )

  // ---- 多口径对比图地区筛选 ----

  const arrivalMultiRegions = computed<string[]>(() =>
    _collectRegionNames(chartDataSheets.value, ARRIVAL_CALIBERS, 'mofcom-arrival')
  )

  const shipmentMultiRegions = computed<string[]>(() =>
    _collectRegionNames(chartDataSheets.value, SHIPMENT_CALIBERS, 'mofcom-shipment')
  )

  // ---- 导出 ----

  function exportToExcel() {
    doExport(chartDataSheets.value)
  }

  // ---- 初始化 ----

  const cpiStore = useMacroAnalysisStore()

  onMounted(() => {
    fetchAllData()
  })

  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    () => {
      fetchAllData()
    }
  )

  // ---- Return ----

  return {
    loading,
    error,
    exportReady,
    matchedSheetNames,
    arrivalCaliber,
    shipmentCaliber,
    multiArrivalRegion,
    multiShipmentRegion,
    arrivalMultiRegions,
    shipmentMultiRegions,
    ARRIVAL_CALIBERS: ARRIVAL_CALIBERS as unknown as string[],
    SHIPMENT_CALIBERS: SHIPMENT_CALIBERS as unknown as string[],
    CALIBER_LABELS,
    ...mofcom,
    ...huiyi,
    huiyiDimension,
    huiyiShowAll,
    huiyiTopN,
    switchHuiyiDimension: (dim: 'province' | 'country') => {
      huiyiDimension.value = dim
    },
    CUSTOMS_TOTAL_METRICS,
    customsTotalMetric,
    customsTradeModeProduct,
    customsCategoryProducts,
    PROVINCE_PRODUCT_OPTIONS,
    customsProvinceProduct,
    customsProvinceMetric,
    refetchCustoms,
    ...customs,
    fetchAllData,
    exportToExcel
  }
}
