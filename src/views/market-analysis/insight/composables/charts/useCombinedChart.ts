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
    showArea: store.chartShowFittedLines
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
        lineStyle: { type: 'dashed' as const, width: 2, color: '#f59e0b', opacity: 0.7 },
        itemStyle: { color: '#f59e0b' },
        symbol: 'diamond',
        symbolSize: 6,
        showInLegend: true,
        legendHoverLink: true,
        z: 5,
        tooltip: {
          valueFormatter: (value: any) =>
            value != null ? `${Number(value).toLocaleString('zh-CN')} 吨` : '-'
        }
      }
    ]
  })()

  // 层次调和：校准后预测线（叠加到总量趋势图）
  // v2: 支持历史区间调和值，绿色虚线覆盖历史区间 + 未来预测点
  const reconciliationLine = (() => {
    const results = store.reconciliationResults as Record<string, any> | null
    const algo = store.reconciliationAlgorithm as string
    if (!results || !results[algo] || results[algo].status !== 'success') return []

    const reconciledForecasts = results[algo].reconciled_forecasts as Record<string, number>
    if (!reconciledForecasts || Object.keys(reconciledForecasts).length === 0) return []

    const reconciledTotal = results[algo].reconciled_total as number
    if (reconciledTotal == null) return []

    const algoLabel = algo === 'proportional' ? '比例' : algo === 'ols' ? 'OLS' : 'MinT'

    // v2: 优先使用历史调和值序列，构建完整的绿色虚线（历史 + 预测）
    const historyTotal = results[algo].reconciled_history_total as number[] | null | undefined
    const historyMonths = results[algo].history_months as string[] | null | undefined

    if (
      historyTotal &&
      historyMonths &&
      historyTotal.length > 0 &&
      historyMonths.length === historyTotal.length
    ) {
      // 有历史调和数据：构建完整时间线（历史区间调和值 + 最后一个预测月校准值）
      const forecastData = totalTriplet[2]?.data as (number | null)[] | undefined
      const forecastMonths = months.filter((m: string, i: number) => {
        return forecastData && i < forecastData.length && forecastData[i] !== null
      })

      const rcData = months.map((m: string) => {
        // 历史区间：查找对应调和值
        const hIdx = historyMonths.indexOf(m)
        if (hIdx >= 0) {
          return historyTotal[hIdx]
        }
        // 预测区：仅在最后一个预测月放置校准值
        const fIdx = forecastMonths.indexOf(m)
        if (fIdx === forecastMonths.length - 1) {
          return reconciledTotal
        }
        return null
      })

      return [
        {
          name: `校准后总量 (${algoLabel})`,
          type: 'line' as const,
          data: rcData,
          lineStyle: { type: 'dashed' as const, width: 2, color: '#10b981' },
          itemStyle: { color: '#10b981' },
          symbol: 'diamond',
          symbolSize: 8,
          showInLegend: true,
          legendHoverLink: true,
          z: 5,
          tooltip: {
            valueFormatter: (value: any) =>
              value != null ? `${Number(value).toLocaleString('zh-CN')} 吨` : '-'
          }
        }
      ]
    }

    // 回退：无历史调和数据，仅在最后一个预测月放置校准值
    const forecastData = totalTriplet[2]?.data as (number | null)[] | undefined
    const forecastMonths = months.filter((m: string, i: number) => {
      return forecastData && i < forecastData.length && forecastData[i] !== null
    })

    const rcData = months.map((m: string) => {
      const fIdx = forecastMonths.indexOf(m)
      if (fIdx === forecastMonths.length - 1) {
        return reconciledTotal
      }
      return null
    })

    return [
      {
        name: `校准后总量 (${algoLabel})`,
        type: 'line' as const,
        data: rcData,
        lineStyle: { type: 'dashed' as const, width: 2, color: '#10b981' },
        itemStyle: { color: '#10b981' },
        symbol: 'diamond',
        symbolSize: 8,
        showInLegend: true,
        legendHoverLink: true,
        z: 5,
        tooltip: {
          valueFormatter: (value: any) =>
            value != null ? `${Number(value).toLocaleString('zh-CN')} 吨` : '-'
        }
      }
    ]
  })()

  const legendSelected: Record<string, boolean> = {
    [SERIES_LABELS.total_import]: true,
    [`${SERIES_LABELS.total_import}（预测）`]: true,
    ...(store.topDownTotalTimeline && store.topDownTotalTimeline.length > 0
      ? { '总量独立预测（基准）': true }
      : {}),
    ...(reconciliationLine.length > 0 ? { [reconciliationLine[0].name]: true } : {})
  }
  visibleCountryKeys.forEach((key) => {
    // 各国只显示实际值 Legend 条目，拟合/预测线通过 showInLegend:false 隐藏
    legendSelected[SERIES_LABELS[key]] = true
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
        ...(reconciliationLine.length > 0 ? [reconciliationLine[0].name] : []),
        ...visibleCountryKeys.map((k) => SERIES_LABELS[k])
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
      ...topDownBenchmarkLine,
      ...reconciliationLine,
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
