/**
 * useCountryShareChart.ts
 * 国别份额堆叠柱图配置构建器
 */
import { getCssVar } from '@/utils/ui/colors'
import type { EChartsCoreOption } from '@/plugins/echarts'
import type { MarketInsightChartRow as _MarketInsightChartRow } from '@/api/market/market-insight'
import { primaryColor, withAlpha } from '@/utils/ui/runtime-theme'
import {
  SERIES_LABELS,
  SERIES_COLORS,
  COUNTRY_KEYS,
  type TooltipParam,
  computeMaxForecastMonth,
  buildSeriesTimeline
} from './chartUtils'

export function buildCountryShareChartOption(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store: any,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  externals: { dualChartMonths: any; topCountryShareSummary: any },
  formatters: {
    formatDecimal: (v: number) => string
    formatMonthAxis: (m: string) => string
    normalizeMonthText: (m: string) => string
    buildMonthRangeFromList: (m: string[]) => string[]
  },
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  useChartHelpers: any
): EChartsCoreOption {
  const { dualChartMonths, topCountryShareSummary } = externals
  const { formatDecimal, formatMonthAxis, normalizeMonthText, buildMonthRangeFromList } = formatters
  const {
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getTooltipStyle,
    getLegendStyle,
    getGridWithLegend
  } = useChartHelpers

  const allMonths = dualChartMonths.value
  const latestActualMonth =
    store.summary?.quality?.month_end_end?.slice(0, 7) ||
    store.summary?.quality?.raw_end?.slice(0, 7) ||
    ''
  const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string
  const visibleCountryKeys = COUNTRY_KEYS.filter((key) =>
    store.countryStructureRows.some(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      (row: any) => row[key as keyof _MarketInsightChartRow] !== undefined
    )
  )
  const totalTimeline = buildSeriesTimeline('total_import', store, {
    normalizeMonthText,
    buildMonthRangeFromList
  })
  const timelineMonthSet = new Set(totalTimeline.map((p) => p.month))
  const months = allMonths.filter((m: string) => timelineMonthSet.has(m))
  const totalPointMap = new Map(totalTimeline.map((point) => [point.month, point]))
  const historyCountryMap = new Map<string, Record<string, number | null>>()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store.countryStructureRows.forEach((row: any) => {
    const month = normalizeMonthText(row.month) || row.month
    const normalizedRow = Object.fromEntries(
      Object.entries(row as Record<string, unknown>).map(([key, value]) => [
        key,
        typeof value === 'number' || value === null ? (value as number | null) : null
      ])
    ) as Record<string, number | null>
    historyCountryMap.set(month, normalizedRow)
  })
  const forecastCountryMap = new Map<string, Record<string, number | null>>()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store.forecastTimelineRows.forEach((row: any) => {
    const month = normalizeMonthText(row.month) || row.month
    if (!COUNTRY_KEYS.includes(row.country)) return
    const existing = forecastCountryMap.get(month) || {}
    existing[row.country] = row.forecast_value ?? null
    forecastCountryMap.set(month, existing)
  })

  // 每月总量 Map，用于 tooltip 中动态计算比例
  const monthTotalMap = new Map<string, number>()

  const series = visibleCountryKeys.map((seriesKey: string) => {
    // 检查是否有调和数据可用于预测期份额计算
    const currentAlgo = store.reconciliationAlgorithm || 'ols'
    const reconciledResult = store.reconciliationResults?.[currentAlgo]
    const hasReconciledForecasts =
      reconciledResult?.status === 'success' &&
      reconciledResult?.reconciled_forecasts &&
      Object.keys(reconciledResult.reconciled_forecasts).length > 0
    const reconciledForecasts = reconciledResult?.reconciled_forecasts as
      | Record<string, number>
      | undefined
    const reconciledTotal = reconciledResult?.reconciled_total as number | undefined

    return {
      name: SERIES_LABELS[seriesKey],
      type: 'bar' as const,
      stack: 'country-share',
      barMaxWidth: 20,
      itemStyle: { color: SERIES_COLORS[seriesKey], opacity: 0.92 },
      emphasis: { focus: 'series' as const },
      data: months.map((month: string) => {
        const totalPoint = totalPointMap.get(month)
        const isForecastMonth = totalPoint?.actual == null && totalPoint?.forecast != null

        // 预测期优先使用调和数据
        if (isForecastMonth && hasReconciledForecasts && reconciledForecasts && reconciledTotal) {
          const rcValue = reconciledForecasts[seriesKey]
          if (rcValue != null && reconciledTotal > 0) {
            // 记录总量（调和总量），用于 tooltip 计算比例
            if (!monthTotalMap.has(month)) {
              monthTotalMap.set(month, reconciledTotal)
            }
            return rcValue
          }
        }

        const rawValue = isForecastMonth
          ? (forecastCountryMap.get(month)?.[seriesKey] ?? null)
          : (historyCountryMap.get(month)?.[seriesKey] ?? null)
        const totalValue = isForecastMonth
          ? (totalPoint?.forecast ?? null)
          : (totalPoint?.actual ?? null)
        if (
          rawValue === null ||
          rawValue === undefined ||
          totalValue === null ||
          totalValue === undefined ||
          totalValue <= 0
        )
          return null
        // 记录总量，用于 tooltip 计算比例
        if (!monthTotalMap.has(month)) {
          monthTotalMap.set(month, totalValue)
        }
        return rawValue
      })
    }
  })
  const topThreeCountryKeys = topCountryShareSummary.value
    .slice(0, 3)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    .map((item: any) =>
      Object.keys(SERIES_LABELS).find(
        (key) => SERIES_LABELS[key as keyof typeof SERIES_LABELS] === item.label
      )
    )
  const legendSelected = visibleCountryKeys.reduce<Record<string, boolean>>((acc, key) => {
    acc[SERIES_LABELS[key]] = store.chartShowCountryShare || topThreeCountryKeys.includes(key)
    return acc
  }, {})
  const showDataZoom = months.length > 12
  const historyWindow = Math.max(3, store.historyWindow || 18)
  const forecastHorizon = Math.max(1, store.forecastHorizon || 1)
  const totalWindow = historyWindow + forecastHorizon
  const forecastWindowStart = showDataZoom ? Math.max(months.length - totalWindow, 0) : 0

  return {
    tooltip: {
      ...getTooltipStyle('axis'),
      axisPointer: {
        type: 'shadow',
        label: {
          backgroundColor: 'var(--el-fill-color)',
          color: 'var(--el-text-color-primary)',
          borderColor: 'var(--el-border-color)',
          borderWidth: 1,
          padding: [4, 8]
        }
      },
      formatter: (params: TooltipParam[]) => {
        if (!Array.isArray(params) || params.length === 0) return ''
        const label = params[0].axisValue || params[0].name || ''
        const stage =
          latestActualMonth && String(label) > formatMonthAxis(latestActualMonth)
            ? '预测区'
            : '历史区'

        // 查找当前月份在 months 中的原始值（未 format 的 YYYY-MM 格式）
        const monthIdx = months.findIndex((m: string) => formatMonthAxis(m) === String(label))
        const rawMonth = monthIdx >= 0 ? months[monthIdx] : null
        const monthTotal = rawMonth ? (monthTotalMap.get(rawMonth) ?? 0) : 0

        const lines = params
          .filter((item: TooltipParam) => item.value !== null && item.value !== undefined)
          .sort((a: TooltipParam, b: TooltipParam) => Number(b.value) - Number(a.value))
          .map((item: TooltipParam) => {
            const value = item.value as number
            const percent = monthTotal > 0 ? (value / monthTotal) * 100 : 0
            return `${item.marker}${item.seriesName}: ${percent.toFixed(1)}% (${formatDecimal(value)}吨)`
          })
        return [label, `阶段：${stage}`, ...lines].join('<br/>')
      }
    },
    axisPointer: {
      link: [{ xAxisIndex: 'all' }],
      label: { backgroundColor: 'var(--insight-surface-strong)' }
    },
    legend: {
      ...getLegendStyle('top', { top: 2 }),
      selected: legendSelected
    },
    grid: getGridWithLegend(true, 'top', { left: 12, right: 24, bottom: showDataZoom ? 84 : 18 }),
    dataZoom: showDataZoom
      ? [
          {
            type: 'inside',
            xAxisIndex: 0,
            filterMode: 'none',
            startValue: forecastWindowStart,
            endValue: months.length - 1,
            moveOnMouseMove: true
          },
          {
            type: 'slider',
            xAxisIndex: 0,
            height: 24,
            bottom: 18,
            filterMode: 'none',
            startValue: forecastWindowStart,
            endValue: months.length - 1,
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
        formatter: (value: number) => `${formatDecimal(value)}吨`
      },
      splitLine: getSplitLineStyle()
    },
    series,
    markLine:
      latestActualMonth && currentTargetMonth
        ? {
            silent: true,
            symbol: 'none',
            label: {
              show: true,
              formatter: '分界线',
              color: getCssVar('--default-box-color') || '#ffffff',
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
        : undefined
  }
}
