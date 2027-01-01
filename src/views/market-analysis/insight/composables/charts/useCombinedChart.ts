/**
 * useCombinedChart.ts
 * 进口量走势图（combined chart）配置构建器
 */
import { getCssVar } from '@/utils/ui/colors'
import type { EChartsCoreOption } from '@/plugins/echarts'
import { chartToken } from '../chartTokens'
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'
import {
  SERIES_LABELS,
  COUNTRY_KEYS,
  type TooltipParam,
  computeMaxForecastMonth,
  buildLineTriplet,
  buildSeriesTimeline,
  hasCountrySeriesData
} from './chartUtils'

export function buildCombinedChartOption(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store: any,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  externals: { dualChartMonths: any },
  formatters: {
    formatDecimal: (v: number) => string
    formatMonthAxis: (m: string) => string
    normalizeMonthText: (m: string) => string
    buildMonthRangeFromList: (m: string[]) => string[]
  },
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  useChartHelpers: any
): EChartsCoreOption {
  const { dualChartMonths } = externals
  const { formatDecimal, formatMonthAxis, normalizeMonthText, buildMonthRangeFromList } = formatters
  const {
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getLegendStyle,
    getGridWithLegend
  } = useChartHelpers

  const allMonths = dualChartMonths.value
  const latestActualMonth =
    store.summary?.quality?.month_end_end?.slice(0, 7) ||
    store.summary?.quality?.raw_end?.slice(0, 7) ||
    ''
  const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string

  const totalTimeline = buildSeriesTimeline('total_import', store, {
    normalizeMonthText,
    buildMonthRangeFromList
  })
  const timelineMonthSet = new Set(totalTimeline.map((p) => p.month))
  const months = allMonths.filter((m: string) => timelineMonthSet.has(m))
  const visibleCountryKeys = COUNTRY_KEYS.filter((key) => hasCountrySeriesData(store, key))

  const totalTriplet = buildLineTriplet('total_import', months, totalTimeline, {
    lineWidth: 3.5,
    showFitted: store.chartShowFittedLines
  })

  const forecastData0 = totalTriplet[2]?.data as (number | null)[] | undefined
  const firstForecastMonth =
    forecastData0 && Array.isArray(forecastData0)
      ? (months.find((m: string, i: number) => forecastData0[i] !== null) ?? null)
      : null

  const showDataZoom = months.length > 12
  const latestActualIndex =
    latestActualMonth && months.includes(latestActualMonth) ? months.indexOf(latestActualMonth) : 0
  const historyWindow = Math.max(3, store.historyWindow || 18)
  const forecastHorizon = Math.max(1, store.forecastHorizon || 1)
  const totalWindow = historyWindow + forecastHorizon
  const forecastWindowStart = showDataZoom ? Math.max(latestActualIndex - (totalWindow - 1), 0) : 0
  const targetMonthIndex =
    currentTargetMonth && months.includes(currentTargetMonth)
      ? months.indexOf(currentTargetMonth)
      : months.length - 1
  const forecastEndMonth = computeMaxForecastMonth(
    currentTargetMonth,
    Math.max(1, store.forecastHorizon || 1)
  )
  const forecastEndIndex = months.includes(forecastEndMonth)
    ? months.indexOf(forecastEndMonth)
    : months.length - 1
  const zoomEndValue = Math.max(targetMonthIndex, forecastEndIndex)

  const countryTriplets = visibleCountryKeys.flatMap((key) => {
    const timeline = buildSeriesTimeline(key, store, {
      normalizeMonthText,
      buildMonthRangeFromList
    })
    const timelineMonthSet = new Set(timeline.map((p) => p.month))
    const alignedMonths = months.filter((m: string) => timelineMonthSet.has(m))
    return buildLineTriplet(key, alignedMonths, timeline, {
      lineWidth: 2,
      showFitted: store.chartShowFittedLines
    })
  })

  // 80% 置信带：从预测明细中取 total_import 的上下界，叠加为堆叠面积
  const forecastBandSeries = (() => {
    const rows = (store.forecastTimelineRows || []) as Array<{
      month?: string | null
      country?: string | null
      lower_bound?: number | null
      upper_bound?: number | null
    }>
    const bands = new Map<string, { lower: number; upper: number }>()
    for (const row of rows) {
      if (row.country !== 'total_import') continue
      const month = normalizeMonthText(row.month ?? '') ?? ''
      const lower = Number(row.lower_bound)
      const upper = Number(row.upper_bound)
      if (!month || !Number.isFinite(lower) || !Number.isFinite(upper)) continue
      bands.set(month, { lower, upper })
    }
    if (!bands.size) return []
    const lowerData: (number | null)[] = months.map(
      (m: string): number | null => bands.get(m)?.lower ?? null
    )
    const deltaData: (number | null)[] = months.map((m: string): number | null => {
      const band = bands.get(m)
      return band ? Math.max(band.upper - band.lower, 0) : null
    })
    if (lowerData.every((value) => value === null)) return []
    const baseSeries = {
      type: 'line' as const,
      stack: 'forecast_band',
      symbol: 'none' as const,
      silent: true,
      legendHoverLink: false,
      tooltip: { show: false },
      lineStyle: { opacity: 0 },
      z: 1
    }
    return [
      { ...baseSeries, name: '__band_lower__', data: lowerData },
      {
        ...baseSeries,
        name: '__band_span__',
        data: deltaData,
        areaStyle: { color: withAlpha(primaryColor(), 0.12), opacity: 1 }
      }
    ]
  })()

  // Top-Down 基准虚线：仅当 store.topDownTotalTimeline 有数据时叠加
  const topDownBenchmarkLine = (() => {
    const tdTimeline = store.topDownTotalTimeline as number[] | undefined
    if (!tdTimeline || tdTimeline.length === 0) return []

    // 找出预测区的月份（即 totalTriplet 第3个 series 中 data 非 null 的月份）
    const forecastData = totalTriplet[2]?.data as (number | null)[] | undefined
    const forecastMonths = months.filter((m: string, i: number) => {
      return forecastData && i < forecastData.length && forecastData[i] !== null
    })

    // 按月份对齐 Top-Down 预测值：仅预测区有值，历史区为 null
    const tdData = months.map((m: string) => {
      const fIdx = forecastMonths.indexOf(m)
      if (fIdx >= 0 && fIdx < tdTimeline.length) {
        return tdTimeline[fIdx]
      }
      return null
    })

    return [
      {
        name: '总量独立预测（基准）',
        type: 'line' as const,
        data: tdData,
        lineStyle: {
          type: 'dashed' as const,
          width: 2,
          color: chartToken('--art-gray-500'),
          opacity: 0.7
        },
        itemStyle: { color: chartToken('--art-gray-500') },
        symbol: 'diamond',
        symbolSize: 6,
        showInLegend: true,
        legendHoverLink: true,
        z: 5,
        tooltip: {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          valueFormatter: (value: any) =>
            value != null ? `${Number(value).toLocaleString('zh-CN')} 吨` : '-'
        }
      }
    ]
  })()

  const legendSelected: Record<string, boolean> = {
    [SERIES_LABELS.total_import]: true,
    [`${SERIES_LABELS.total_import}（预测）`]: store.chartShowFittedLines,
    ...(store.topDownTotalTimeline && store.topDownTotalTimeline.length > 0
      ? { '总量独立预测（基准）': true }
      : {})
  }
  visibleCountryKeys.forEach((key) => {
    legendSelected[SERIES_LABELS[key]] = true
    legendSelected[`${SERIES_LABELS[key]}（预测）`] = store.chartShowFittedLines
  })

  const tooltipFormatter = (params: TooltipParam[]) => {
    if (!Array.isArray(params) || params.length === 0) return ''
    const label = params[0].axisValue || params[0].name || ''
    const isForecasting = firstForecastMonth && String(label) >= formatMonthAxis(firstForecastMonth)
    const lines: string[] = []
    const seen = new Set<string>()
    params.forEach((item: TooltipParam) => {
      if (!item.seriesName) return
      if (item.value === null || item.value === undefined) return
      const key = item.seriesName
      if (seen.has(key)) return
      seen.add(key)
      lines.push(`${item.marker}${item.seriesName}: ${formatDecimal(item.value)} 吨`)
    })
    return [`${label}`, `阶段：${isForecasting ? '预测区' : '历史区'}`, ...lines].join('<br/>')
  }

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
        `${SERIES_LABELS.total_import}（预测）`,
        ...(store.topDownTotalTimeline && store.topDownTotalTimeline.length > 0
          ? ['总量独立预测（基准）']
          : []),
        ...visibleCountryKeys.flatMap((k) => [SERIES_LABELS[k], `${SERIES_LABELS[k]}（预测）`])
      ],
      selected: legendSelected
    },
    grid: getGridWithLegend(true, 'top', { left: 16, right: 24, bottom: showDataZoom ? 84 : 18 }),
    dataZoom: showDataZoom
      ? [
          {
            type: 'inside',
            xAxisIndex: 0,
            filterMode: 'none',
            startValue: forecastWindowStart,
            endValue: zoomEndValue,
            zoomLock: false,
            moveOnMouseMove: true
          },
          {
            type: 'slider',
            xAxisIndex: 0,
            height: 24,
            bottom: 18,
            filterMode: 'none',
            startValue: forecastWindowStart,
            endValue: zoomEndValue,
            brushSelect: false
          }
        ]
      : [],
    xAxis: {
      type: 'category',
      data: months.map((month: string) => formatMonthAxis(month)),
      ...(() => {
        if (!currentTargetMonth || !months.includes(currentTargetMonth)) return {}
        const horizonCap = computeMaxForecastMonth(
          currentTargetMonth,
          Math.max(1, store.forecastHorizon || 1)
        )
        const maxIdx = months.includes(horizonCap) ? months.indexOf(horizonCap) : months.length - 1
        return { max: maxIdx }
      })(),
      axisLine: getAxisLineStyle(),
      axisLabel: getAxisLabelStyle(),
      axisTick: getAxisTickStyle(),
      axisPointer: { show: true, label: { show: true } }
    },
    yAxis: {
      type: 'value',
      axisLine: getAxisLineStyle(false),
      axisLabel: {
        ...getAxisLabelStyle(),
        formatter: (value: number) => `${Math.round(value).toLocaleString('zh-CN')}`
      },
      splitLine: getSplitLineStyle()
    },
    series: [
      ...forecastBandSeries,
      ...totalTriplet,
      ...topDownBenchmarkLine,
      ...countryTriplets,
      ...(latestActualMonth
        ? [
            {
              name: '__forecast_divider__',
              type: 'line' as const,
              data: [],
              silent: true,
              legendHoverLink: false,
              tooltip: { show: false },
              markLine: {
                silent: true,
                symbol: 'none',
                label: {
                  show: true,
                  formatter: '分界线',
                  color: getCssVar('--default-box-color'),
                  backgroundColor: withAlpha(primaryColor(), 0.85),
                  borderColor: withAlpha(primaryColor(), 1),
                  borderWidth: 1,
                  padding: [4, 10],
                  borderRadius: 4,
                  fontWeight: 600
                },
                lineStyle: {
                  type: 'dashed' as const,
                  color: 'var(--el-color-primary)',
                  width: 2,
                  opacity: 0.9
                },
                data: [{ xAxis: formatMonthAxis(latestActualMonth) }]
              }
            }
          ]
        : [])
    ]
  }
}
