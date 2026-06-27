/**
 * useInsightCharts
 * 行情分析页：ECharts 图表配置、双图联动、watch 触发重绘
 *
 * 壳组件：管理 useChart 实例、watch、双图联动、refreshCharts
 * 图表配置构建器拆分到 charts/ 子目录
 */
// @ts-nocheck
import { nextTick, ref, watch, computed, onUnmounted, getCurrentInstance } from 'vue'
import { useChart } from '@/hooks'
import type { EChartsCoreOption } from '@/plugins/echarts'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { COUNTRY_KEYS } from './useInsightState'
import { useInsightFormatters } from './useInsightFormatters'
import type { useInsightComputed } from './useInsightComputed'
import { buildCombinedChartOption } from './charts/useCombinedChart'
import { buildCountryShareChartOption } from './charts/useCountryShareChart'
import { buildSeasonalChartOption } from './charts/useSeasonalChart'

/** 传入 computed 模块的关键 computed 即可 */
interface InsightChartsExternals {
  dualChartMonths: ReturnType<typeof useInsightComputed>['dualChartMonths']
  topCountryShareSummary: ReturnType<typeof useInsightComputed>['topCountryShareSummary']
  selectedSeasonalKeys: ReturnType<typeof useInsightComputed>['selectedSeasonalKeys']
}

export function useInsightCharts(externals: InsightChartsExternals) {
  const store = useMarketInsightStore()
  const { dualChartMonths, topCountryShareSummary, selectedSeasonalKeys } = externals
  const { formatDecimal, formatMonthAxis, buildMonthRangeFromList, normalizeMonthText } =
    useInsightFormatters()

  // ── useChart 实例 ─────────────────────────────────────────────
  const {
    chartRef: combinedChartRef,
    initChart: initCombinedChart,
    updateChart: updateCombinedChart,
    getChartInstance: getCombinedChartInstance,
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getTooltipStyle,
    getLegendStyle,
    getGridWithLegend
  } = useChart()

  const {
    chartRef: countryShareChartRef,
    initChart: initCountryShareChart,
    updateChart: updateCountryShareChart,
    getChartInstance: getCountryShareChartInstance
  } = useChart()

  const {
    chartRef: seasonalChartRef,
    initChart: initSeasonalChart,
    updateChart: updateSeasonalChart
  } = useChart()

  // ── useChart 辅助函数包（传给图表构建器）────────────────────
  const useChartHelpers = {
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getTooltipStyle,
    getLegendStyle,
    getGridWithLegend
  }

  // ── formatters 包（传给图表构建器）──────────────────────────
  const formatters = {
    formatDecimal,
    formatMonthAxis,
    normalizeMonthText,
    buildMonthRangeFromList
  }

  // ── 定时器清理（P1-10）────────────────────────────
  const structureTimerId = ref<number | null>(null)
  const seasonalTimerId = ref<number | null>(null)

  // ── 图表更新摘要（替代 deep:true 8 源监听）────────
  const chartUpdateDigest = computed(() => {
    const tl = store.forecastTimelineRows
    const ts = store.totalSeriesRows
    const cs = store.countryStructureRows
    const bc = store.backcastRows
    return [
      tl?.length ?? 0,
      ts?.length ?? 0,
      cs?.length ?? 0,
      bc?.length ?? 0,
      store.targetMonth,
      store.forecastHorizon,
      store.activeSection,
      store.chartShowForecastBand,
      store.chartShowCountryShare,
      JSON.stringify(tl?.slice(0, 3).map((r) => r?.month)),
      JSON.stringify(tl?.slice(-3).map((r) => r?.month)),
      JSON.stringify(ts?.slice(0, 3).map((r) => r?.month)),
      JSON.stringify(ts?.slice(-3).map((r) => r?.month)),
      JSON.stringify(cs?.slice(0, 3).map((r) => r?.month)),
      JSON.stringify(cs?.slice(-3).map((r) => r?.month))
    ].join('|')
  })

  // ── 双图联动 ──────────────────────────────────────
  const dualChartSyncLock = ref(false)

  const syncDualChartZoom = (source: 'top' | 'bottom') => {
    if (dualChartSyncLock.value) return
    const sourceChart =
      source === 'top' ? getCombinedChartInstance() : getCountryShareChartInstance()
    const targetChart =
      source === 'top' ? getCountryShareChartInstance() : getCombinedChartInstance()
    if (!sourceChart || !targetChart) return

    const sourceOption = sourceChart.getOption()
    const zoom = Array.isArray(sourceOption?.dataZoom) ? sourceOption.dataZoom[0] : null
    if (!zoom) return

    dualChartSyncLock.value = true
    try {
      targetChart.dispatchAction({
        type: 'dataZoom',
        start: typeof zoom.start === 'number' ? zoom.start : undefined,
        end: typeof zoom.end === 'number' ? zoom.end : undefined,
        startValue: zoom.startValue,
        endValue: zoom.endValue
      })
    } finally {
      window.setTimeout(() => {
        dualChartSyncLock.value = false
      }, 0)
    }
  }

  const bindDualChartSync = async () => {
    await nextTick()
    const topChart = getCombinedChartInstance()
    const bottomChart = getCountryShareChartInstance()
    if (!topChart || !bottomChart) return

    topChart.off('dataZoom')
    bottomChart.off('dataZoom')

    topChart.on('dataZoom', () => syncDualChartZoom('top'))
    bottomChart.on('dataZoom', () => syncDualChartZoom('bottom'))
  }

  // ── 图表配置构建（委托给子模块）──────────────────────────────
  const buildCombined = (): EChartsCoreOption =>
    buildCombinedChartOption(store, { dualChartMonths }, formatters, useChartHelpers)

  const buildCountryShare = (): EChartsCoreOption =>
    buildCountryShareChartOption(
      store,
      { dualChartMonths, topCountryShareSummary },
      formatters,
      useChartHelpers
    )

  const buildSeasonal = (): EChartsCoreOption =>
    buildSeasonalChartOption(
      store,
      { selectedSeasonalKeys },
      { formatDecimal },
      useChartHelpers
    )

  // ── refreshCharts ──────────────────────────────────────────────
  const refreshCharts = async () => {
    await nextTick()
    initCombinedChart(buildCombined(), dualChartMonths.value.length === 0)
    initCountryShareChart(
      buildCountryShare(),
      COUNTRY_KEYS.every((key) =>
        store.countryStructureRows.some((row: any) => row[key] !== undefined)
      )
    )
    await bindDualChartSync()
    const hasAnyDecomposition = Object.values(store.seasonalDecompositionMap).some(
      (d) => d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
    )
    initSeasonalChart(buildSeasonal(), !hasAnyDecomposition)
  }

  // ── watch（P1-10 优化：computed digest 替代 deep:true）──────────────────────

  watch(
    chartUpdateDigest,
    async () => {
      await nextTick()
      if (store.activeSection !== 'overview') return
      updateCombinedChart(buildCombined())
      updateCountryShareChart(buildCountryShare())
      await bindDualChartSync()
    },
    { immediate: false }
  )

  watch(
    () => store.activeSection,
    async (section) => {
      if (section === 'overview') {
        await nextTick()
        initCombinedChart(buildCombined(), dualChartMonths.value.length === 0)
        initCountryShareChart(
          buildCountryShare(),
          COUNTRY_KEYS.every((key) =>
            store.countryStructureRows.some((row: any) => row[key] !== undefined)
          )
        )
        updateCombinedChart(buildCombined())
        updateCountryShareChart(buildCountryShare())
        await bindDualChartSync()
      }
      if (section === 'structure') {
        await nextTick()
        await nextTick()
        if (structureTimerId.value !== null) clearTimeout(structureTimerId.value)
        structureTimerId.value = window.setTimeout(() => {
          structureTimerId.value = null
          const hasAny = Object.values(store.seasonalDecompositionMap).some(
            (d) => d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
          )
          initSeasonalChart(buildSeasonal(), !hasAny)
          updateSeasonalChart(buildSeasonal())
        }, 80)
      }
    },
    { flush: 'post' }
  )

  watch(
    [
      () => store.selectedSeasonalSeries,
      () => store.seasonalDecompositionMap,
      () => store.availableColumns,
      () => store.activeSection
    ],
    async () => {
      if (store.activeSection !== 'structure') return
      await nextTick()
      await nextTick()
      if (seasonalTimerId.value !== null) clearTimeout(seasonalTimerId.value)
      seasonalTimerId.value = window.setTimeout(() => {
        seasonalTimerId.value = null
        const hasAny = Object.values(store.seasonalDecompositionMap).some(
          (d) => d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
        )
        initSeasonalChart(buildSeasonal(), !hasAny)
        updateSeasonalChart(buildSeasonal())
      }, 60)
    },
    { immediate: false }
  )

  // ── 专门等 DOM 就绪后再初始化季节分解图 ────────────────────
  watch(
    () => seasonalChartRef.value,
    (el, _prevEl) => {
      if (!el) return
      const hasAny = Object.values(store.seasonalDecompositionMap).some(
        (d) => d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
      )
      initSeasonalChart(buildSeasonal(), !hasAny)
    },
    { immediate: true }
  )

  // ── 组件卸载时清理 timers ──────────────────────────────
  if (getCurrentInstance()) {
    onUnmounted(() => {
      if (structureTimerId.value !== null) {
        clearTimeout(structureTimerId.value)
        structureTimerId.value = null
      }
      if (seasonalTimerId.value !== null) {
        clearTimeout(seasonalTimerId.value)
        seasonalTimerId.value = null
      }
    })
  }

  return {
    // chart refs（template 绑 ref）
    combinedChartRef,
    countryShareChartRef,
    seasonalChartRef,
    // 供 index.vue onActivated 调用
    updateCombinedChart,
    updateSeasonalChart,
    buildCombinedChartOption: buildCombined,
    buildSeasonalChartOption: buildSeasonal,
    // 供 useInsightActions 调用
    refreshCharts
  }
}
