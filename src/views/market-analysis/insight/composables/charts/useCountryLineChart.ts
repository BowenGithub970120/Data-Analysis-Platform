/**
 * useCountryLineChart.ts
 * 多国进口量走势图 composable
 *
 * 核心逻辑：
 * - 重用 chartUtils 的 buildSeriesTimeline / buildLineTriplet 构建 10 条系列
 * - 总计线 3.5px 青色粗线 + 9 国 2px 彩色线
 * - 预测区标记竖线 + Bootstrap 置信区间带（如有）
 *
 * 接入点：Phase 3 → InsightOverviewTab.vue 替换旧 combined chart
 */
import { nextTick, ref, watch, computed, onUnmounted, type Ref } from 'vue'
import type { EChartsCoreOption } from '@/plugins/echarts'
import { useChart } from '@/hooks'
import { SERIES_LABELS, SERIES_COLORS, COUNTRY_KEYS, type TooltipParam } from './chartUtils'
import {
  buildSeriesTimeline,
  buildLineTriplet,
  computeMaxForecastMonth,
  hasCountrySeriesData
} from './chartUtils'

export interface CountryLineChartFormatters {
  formatDecimal: (v: number) => string
  formatMonthAxis: (m: string) => string
  normalizeMonthText: (m: string) => string
  buildMonthRangeFromList: (months: string[]) => string[]
}

export interface CountryLineChartHelpers {
  getAxisLineStyle: () => Record<string, unknown>
  getAxisLabelStyle: () => Record<string, unknown>
  getAxisTickStyle: () => Record<string, unknown>
  getSplitLineStyle: () => Record<string, unknown>
  getLegendStyle: (orient?: string, extra?: Record<string, unknown>) => Record<string, unknown>
  getGridWithLegend: (
    hasLegend: boolean,
    legendOrient?: string,
    extra?: Record<string, unknown>
  ) => Record<string, unknown>
}

export function useCountryLineChart(
  store: any,
  formatters: CountryLineChartFormatters,
  monthsRef: Ref<string[]>
) {
  const { formatDecimal, formatMonthAxis, normalizeMonthText, buildMonthRangeFromList } = formatters

  const countryLineChartRef = ref<HTMLDivElement | null>(null)
  const {
    initChart,
    resizeChart,
    getChartInstance,
    dispose,
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getLegendStyle,
    getGridWithLegend
  } = useChart() as any

  // ── 构建图表配置 ──────────────────────────────────────────────
  function buildOption(): EChartsCoreOption {
    const allMonths = monthsRef.value
    const latestActualMonth =
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      ''
    const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string
    const historyWindow = Math.max(3, store.historyWindow || 18)
    const forecastHorizon = Math.max(1, store.forecastHorizon || 1)

    // ── 总计系列 ────────────────────────────────────────────────
    const totalTimeline = buildSeriesTimeline('total_import', store, {
      normalizeMonthText,
      buildMonthRangeFromList
    })
    const timelineMonthSet = new Set(totalTimeline.map((p) => p.month))
    const months = allMonths.filter((m) => timelineMonthSet.has(m))

    const totalTriplet = buildLineTriplet('total_import', months, totalTimeline, {
      lineWidth: 3.5,
      showArea: true
    })

    const forecastData0 = totalTriplet[2]?.data as (number | null)[] | undefined
    const firstForecastMonth =
      forecastData0 && Array.isArray(forecastData0)
        ? (months.find((_, i) => forecastData0[i] !== null) ?? null)
        : null

    // ── 分国系列 ────────────────────────────────────────────────
    const visibleCountryKeys = COUNTRY_KEYS.filter((key) => hasCountrySeriesData(store, key))

    const countryTriplets = visibleCountryKeys.flatMap((key) => {
      const timeline = buildSeriesTimeline(key, store, {
        normalizeMonthText,
        buildMonthRangeFromList
      })
      const timelineSet = new Set(timeline.map((p) => p.month))
      const alignedMonths = months.filter((m) => timelineSet.has(m))
      return buildLineTriplet(key, alignedMonths, timeline, { lineWidth: 2 })
    })

    // ── DataZoom ────────────────────────────────────────────────
    const showDataZoom = months.length > 12
    const latestActualIndex =
      latestActualMonth && months.includes(latestActualMonth)
        ? months.indexOf(latestActualMonth)
        : 0
    const totalWindow = historyWindow + forecastHorizon
    const forecastWindowStart = showDataZoom
      ? Math.max(0, latestActualIndex - (totalWindow - 1))
      : 0

    const targetMonthIndex =
      currentTargetMonth && months.includes(currentTargetMonth)
        ? months.indexOf(currentTargetMonth)
        : months.length - 1
    const forecastEndMonth = computeMaxForecastMonth(currentTargetMonth, forecastHorizon)
    const forecastEndIndex = months.includes(forecastEndMonth)
      ? months.indexOf(forecastEndMonth)
      : months.length - 1

    // ── Bootstrap 置信区间带 ────────────────────────────────────
    const bootstrapSeries: any[] = []
    if (store.diagnosticsBootstrap?.lower && store.diagnosticsBootstrap?.upper) {
      const lowerData = store.diagnosticsBootstrap.lower as number[]
      const upperData = store.diagnosticsBootstrap.upper as number[]
      const forecastMonths = months.slice(forecastWindowStart)
      const bandData = forecastMonths.map((_, i) => {
        if (i < lowerData.length && i < upperData.length) {
          return [lowerData[i], upperData[i]]
        }
        return null
      })
      if (bandData.some((v) => v !== null)) {
        bootstrapSeries.push({
          name: '置信区间',
          type: 'line',
          data: bandData,
          lineStyle: { opacity: 0 },
          areaStyle: { color: 'rgba(20,184,255,0.12)' },
          showSymbol: false,
          silent: true,
          z: 0
        })
      }
    }

    // ── Legend 选中态 ────────────────────────────────────────────
    const legendSelected: Record<string, boolean> = {
      [SERIES_LABELS.total_import]: true,
      [`${SERIES_LABELS.total_import}（拟合）`]: false as boolean,
      [`${SERIES_LABELS.total_import}（预测）`]: true
    }
    visibleCountryKeys.forEach((key) => {
      legendSelected[SERIES_LABELS[key]] = true
      legendSelected[`${SERIES_LABELS[key]}（拟合）`] = false
      legendSelected[`${SERIES_LABELS[key]}（预测）`] = true
    })

    // ── Tooltip ──────────────────────────────────────────────────
    const tooltipFormatter = (params: TooltipParam[] | TooltipParam) => {
      const arr = Array.isArray(params) ? params : [params]
      if (arr.length === 0) return ''
      const label = arr[0].axisValue || arr[0].name || ''
      const isForecasting =
        firstForecastMonth && String(label) >= formatMonthAxis(firstForecastMonth)
      const lines: string[] = []
      const seen = new Set<string>()
      arr.forEach((item) => {
        if (!item.seriesName) return
        if (item.value === null || item.value === undefined) return
        const key = item.seriesName
        if (seen.has(key)) return
        seen.add(key)
        lines.push(`${item.marker}${item.seriesName}: ${formatDecimal(item.value as number)} 吨`)
      })
      return [`${label}`, `阶段：${isForecasting ? '预测区' : '历史区'}`, ...lines].join('<br/>')
    }

    // ── 组装 Option ─────────────────────────────────────────────
    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'line' },
        formatter: tooltipFormatter
      },
      legend: {
        ...getLegendStyle('top', { top: 2 }),
        data: [
          SERIES_LABELS.total_import,
          `${SERIES_LABELS.total_import}（拟合）`,
          `${SERIES_LABELS.total_import}（预测）`,
          ...visibleCountryKeys.flatMap((k) => [
            SERIES_LABELS[k],
            `${SERIES_LABELS[k]}（拟合）`,
            `${SERIES_LABELS[k]}（预测）`
          ])
        ],
        selected: legendSelected
      },
      grid: getGridWithLegend(true, 'top', { left: 16, right: 24, bottom: showDataZoom ? 84 : 18 }),
      dataZoom: showDataZoom
        ? [
            {
              type: 'slider',
              startValue: months[forecastWindowStart],
              endValue: months[Math.min(forecastEndIndex + 3, months.length - 1)],
              height: 20,
              bottom: 12
            },
            { type: 'inside' }
          ]
        : undefined,
      xAxis: {
        type: 'category',
        data: months,
        axisLabel: {
          ...getAxisLabelStyle(),
          rotate: months.length > 18 ? 45 : 0,
          formatter: (value: string) => formatMonthAxis(value)
        },
        axisLine: getAxisLineStyle(),
        axisTick: getAxisTickStyle()
      },
      yAxis: {
        type: 'value',
        name: '进口量（吨）',
        nameLocation: 'middle',
        nameGap: 48,
        axisLabel: getAxisLabelStyle(),
        splitLine: getSplitLineStyle()
      },
      series: [...totalTriplet, ...countryTriplets, ...bootstrapSeries],
      animation: true,
      animationDuration: 600
    } as EChartsCoreOption
  }

  // ── 初始化图表 ────────────────────────────────────────────────
  let isDisposed = false

  async function initCountryLineChart() {
    await nextTick()
    if (isDisposed || !countryLineChartRef.value) return

    const chart = getChartInstance(countryLineChartRef.value as any)
    if (chart && !chart.isDisposed()) {
      refreshCountryLineChart()
      return
    }

    initChart(countryLineChartRef.value as any, {})
    refreshCountryLineChart()
  }

  function refreshCountryLineChart() {
    if (isDisposed || !countryLineChartRef.value) return
    const chart = getChartInstance(countryLineChartRef.value as any)
    if (!chart || chart.isDisposed()) return

    const option = buildOption()
    chart.setOption(option, { notMerge: true })
  }

  // ── 响应式刷新 ────────────────────────────────────────────────
  watch(monthsRef, () => refreshCountryLineChart(), { deep: false })

  // ── 清理 ──────────────────────────────────────────────────────
  onUnmounted(() => {
    isDisposed = true
    dispose(countryLineChartRef.value as any)
  })

  return {
    countryLineChartRef,
    initCountryLineChart,
    refreshCountryLineChart,
    buildOption,
    dispose
  }
}
