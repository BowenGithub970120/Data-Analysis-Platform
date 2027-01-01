/**
 * useBeefMarketAnalysis — 牛肉市场宏观分析 composable
 *
 * 统一调用 /market-data/macro 接口，获取"牧集数据-宏观数据"分类下的所有字段，
 * 按 factor_name 分组构建时间序列，为各组图表生成 ECharts 配置。
 *
 * 图表完全继承 CPI 折线图的样式基准：配色体系、坐标轴格式、图例样式、tooltip 交互。
 *
 * 实现已按职责拆分到 ./beef-market/* 子模块，本文件仅负责聚合：
 * - beef-macro-data  ：宏观 / 八件套 / 巴西出口 取数与派生状态
 * - beef-market-charts：各图表 ECharts 配置计算属性
 * - beef-market-export：CSV 导出
 */
import { ref, watch } from 'vue'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import dayjs from 'dayjs'
import { useBeefMacroData } from './beef-market/beef-macro-data'
import { useBeefMarketCharts } from './beef-market/beef-market-charts'
import { createBeefMarketExporter } from './beef-market/beef-market-export'
import { CHART_GROUPS } from './beef-market/chart-groups'
import { beefMarketSharedState } from './beef-market/shared-state'
import type { ChartGroup } from './beef-market/types'

export type { MacroTimeSeries, ChartGroup } from './beef-market/types'

export function useBeefMarketAnalysis() {
  const cpiStore = useMacroAnalysisStore()

  const data = useBeefMacroData()
  const { loading, error, allData, dates, exportReady } = data

  const chartGroups = ref<ChartGroup[]>(CHART_GROUPS)

  const charts = useBeefMarketCharts({
    dates,
    allData,
    importedBeef8pc: data.importedBeef8pc,
    brazilExportData: data.brazilExportData,
    getDisplayDateStart: () => cpiStore.displayDateStart || '',
    getDisplayDateEnd: () => cpiStore.displayDateEnd || ''
  })

  const { exportToExcel } = createBeefMarketExporter(dates, allData)

  /** 父组件调用，加载默认日期范围的数据（模块级单例，仅执行一次） */
  function init() {
    if (beefMarketSharedState.initialized) return
    beefMarketSharedState.initialized = true
    const start = cpiStore.displayDateStart || dayjs().subtract(1, 'year').format('YYYY-MM-DD')
    const end = cpiStore.displayDateEnd || dayjs().format('YYYY-MM-DD')
    data.fetchAllData(start, end)
    data.fetchBrazilExportData()
    data.fetchImportedBeef8pcPrice(start, end)
  }

  // 日期变化 → 重新加载（防重复：fetch 内部有 _fetchPromise 去重）
  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    ([start, end]) => {
      if (start && end && beefMarketSharedState.initialized) {
        data.fetchAllData(start, end)
        data.fetchImportedBeef8pcPrice(start, end)
      }
    }
  )

  return {
    loading,
    error,
    allData,
    dates,
    exportReady,
    chartGroups,
    liveCattlePriceOption: charts.liveCattlePriceOption,
    slaughterSubOptions: charts.slaughterSubOptions,
    globalExportOption: charts.globalExportOption,
    chinaExportOption: charts.chinaExportOption,
    chinaExportPriceOption: charts.chinaExportPriceOption,
    wholesalePriceOption: charts.wholesalePriceOption,
    shippingIndexOption: charts.shippingIndexOption,
    brazilExportOption: charts.brazilExportOption,
    beefPorkComparisonOption: charts.beefPorkComparisonOption,
    importedBeefPorkComparisonOption: charts.importedBeefPorkComparisonOption,
    init,
    fetchAllData: data.fetchAllData,
    exportToExcel
  }
}
