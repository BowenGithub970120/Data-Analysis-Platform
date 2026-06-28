/**
 * useCombinedChart.ts
 * 进口量走势图（combined chart）配置构建器
 */
import type { EChartsCoreOption } from '@/plugins/echarts'
import {
  SERIES_LABELS,
  SERIES_COLORS,
  COUNTRY_KEYS,
  type TooltipParam,
  type SeriesItem,
  computeMaxForecastMonth,
  filterByHistoryWindow,
  buildLineTriplet,
  buildSeriesTimeline,
  hasCountrySeriesData
} from './chartUtils'

export function buildCombinedChartOption(
  store: any,
  externals: { dualChartMonths: any },
  formatters: {
    formatDecimal: (v: number) => string
    formatMonthAxis: (m: string) => string
    normalizeMonthText: (m: string) => string
    buildMonthRangeFromList: (m: string[]) => string[]
  },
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
    showArea: true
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
    return buildLineTriplet(key, alignedMonths, timeline, { lineWidth: 2 })
  })

  const legendSelected: Record<string, boolean> = {
    [SERIES_LABELS.total_import]: true,
    [`${SERIES_LABELS.total_import}（拟合）`]: store.chartShowFittedLines,
    [`${SERIES_LABELS.total_import}（预测）`]: true
  }
  visibleCountryKeys.forEach((key) => {
    // Bottom-Up 模式：分国预测线默认可见（各国独立建模后均已产出预测值）
    legendSelected[SERIES_LABELS[key]] = true
    legendSelected[`${SERIES_LABELS[key]}（拟合）`] = false
    legendSelected[`${SERIES_LABELS[key]}（预测）`] = true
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
      ...totalTriplet,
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
                  color: '#ffffff',
                  backgroundColor: 'rgba(64, 158, 255, 0.85)',
                  borderColor: 'rgba(64, 158, 255, 1)',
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
