/**
 * useSeasonalChart.ts
 * 季节分解图配置构建器（3 grid: 趋势/季节/残差）
 */
import type { EChartsCoreOption } from '@/plugins/echarts'
import type { MarketInsightSeriesDecomposition as _MarketInsightSeriesDecomposition } from '@/api/market/market-insight'
import { SERIES_LABELS, SERIES_COLORS, type TooltipParam, type SeriesItem } from './chartUtils'
import { chartToken } from '../chartTokens'

export function buildSeasonalChartOption(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store: any,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  externals: { selectedSeasonalKeys: any },
  formatters: {
    formatDecimal: (v: number) => string
  },
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  useChartHelpers: any
): EChartsCoreOption {
  const { selectedSeasonalKeys } = externals
  const { formatDecimal } = formatters
  const {
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getTooltipStyle
  } = useChartHelpers

  const decompMap = store.seasonalDecompositionMap
  const activeKeys = selectedSeasonalKeys.value

  const parseMonthValue = (value?: string | number | null) => {
    if (value === undefined || value === null) return null
    const text = String(value)
    const match = text.match(/(\d{4})-(\d{2})/)
    if (!match) return null
    return { year: Number(match[1]), month: Number(match[2]) }
  }

  const monthToText = (year: number, month: number) => `${year}-${String(month).padStart(2, '0')}`

  const allMonthValues = activeKeys
    .flatMap((key: string) => {
      const d: _MarketInsightSeriesDecomposition = decompMap[key]!
      return [
        ...d.trend.map((p) => p.date),
        ...d.seasonal.map((p) => p.date),
        ...d.residual.map((p) => p.date)
      ]
    })
    .map((v: string) => parseMonthValue(v))
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    .filter((v: any): v is { year: number; month: number } => v !== null)

  if (allMonthValues.length === 0) {
    return {
      tooltip: getTooltipStyle('axis'),
      legend: { show: false },
      xAxis: [],
      yAxis: [],
      series: []
    }
  }

  const firstMonth = allMonthValues[0]
  const lastMonth = allMonthValues[allMonthValues.length - 1]
  const visibleDates: string[] = []
  let cursorYear = firstMonth.year
  let cursorMonth = firstMonth.month
  while (
    cursorYear < lastMonth.year ||
    (cursorYear === lastMonth.year && cursorMonth <= lastMonth.month)
  ) {
    visibleDates.push(monthToText(cursorYear, cursorMonth))
    cursorMonth += 1
    if (cursorMonth > 12) {
      cursorMonth = 1
      cursorYear += 1
    }
  }

  const showDataZoom = visibleDates.length > 12
  const PART_NAMES = ['趋势', '季节', '残差'] as const
  const series: SeriesItem[] = []
  const legendData: string[] = []

  activeKeys.forEach((countryKey: string) => {
    const decomp: _MarketInsightSeriesDecomposition = decompMap[countryKey]!
    const color = SERIES_COLORS[countryKey] || chartToken('--art-gray-500')
    const label = SERIES_LABELS[countryKey] || decomp.source_label || countryKey

    legendData.push(label)
    ;(
      [
        { points: decomp.trend, smooth: true, lineWidth: 2, areaAlpha: 0.15, axisIndex: 0 },
        { points: decomp.seasonal, smooth: true, lineWidth: 2, areaAlpha: 0.15, axisIndex: 1 },
        { points: decomp.residual, smooth: false, lineWidth: 1.5, areaAlpha: 0.1, axisIndex: 2 }
      ] as const
    ).forEach(({ points, smooth, lineWidth, areaAlpha, axisIndex }) => {
      const pointMap = new Map(points.map((p) => [p.date.slice(0, 7), p.value ?? null]))
      series.push({
        name: label,
        type: 'line' as const,
        xAxisIndex: axisIndex,
        yAxisIndex: axisIndex,
        smooth,
        showSymbol: false,
        connectNulls: false,
        lineStyle: { width: lineWidth, color, opacity: axisIndex === 2 ? 0.8 : 1 },
        areaStyle: areaAlpha ? { color, opacity: areaAlpha } : undefined,
        data: visibleDates.map((date) => pointMap.get(date) ?? null)
      })
    })
  })

  return {
    tooltip: {
      ...getTooltipStyle('axis'),
      trigger: 'axis' as const,
      formatter: (params: TooltipParam[] | TooltipParam) => {
        const arr = Array.isArray(params) ? params : [params]
        if (arr.length === 0) return ''
        const label = arr[0].axisValue || arr[0].name || ''
        const lines = arr
          .filter((p: TooltipParam) => p.value !== null && p.value !== undefined)
          .map(
            (p: TooltipParam) =>
              `${p.seriesName}${p.seriesIndex !== undefined ? `（${PART_NAMES[p.seriesIndex % 3]}）` : ''}: ${formatDecimal(p.value as number)}`
          )
        return lines.length ? `${label}<br/>${lines.join('<br/>')}` : label
      }
    },
    legend: {
      data: legendData,
      top: 2,
      height: 40,
      type: 'scroll',
      textStyle: { fontSize: 11, color: 'var(--insight-text-secondary)' },
      pageTextStyle: { color: 'var(--insight-text-secondary)' },
      icon: 'roundRect',
      itemWidth: 14,
      itemHeight: 8,
      selected: Object.fromEntries(legendData.map((k) => [k, true]))
    },
    grid: [
      { left: 80, right: 20, top: '11%', height: '20%' },
      { left: 80, right: 20, top: '37%', height: '20%' },
      { left: 80, right: 20, top: '63%', height: '20%' }
    ],
    dataZoom: showDataZoom
      ? [
          {
            type: 'inside' as const,
            xAxisIndex: [0, 1, 2],
            filterMode: 'none' as const
          },
          {
            type: 'slider' as const,
            xAxisIndex: [0, 1, 2],
            height: 24,
            bottom: 18,
            filterMode: 'none' as const
          }
        ]
      : [],
    title: [
      {
        text: '趋势项',
        left: 10,
        top: 14,
        textStyle: { fontSize: 12, fontWeight: 700, color: 'var(--insight-text-main)' }
      },
      {
        text: '季节项',
        left: 10,
        top: '29%',
        textStyle: { fontSize: 12, fontWeight: 700, color: 'var(--insight-text-main)' }
      },
      {
        text: '残差项',
        left: 10,
        top: '55%',
        textStyle: { fontSize: 12, fontWeight: 700, color: 'var(--insight-text-main)' }
      }
    ],
    xAxis: [0, 1, 2].map((gridIndex) => ({
      type: 'category' as const,
      gridIndex,
      data: visibleDates,
      axisLine: getAxisLineStyle(),
      axisLabel: getAxisLabelStyle(),
      axisTick: getAxisTickStyle()
    })),
    yAxis: [0, 1, 2].map((gridIndex) => ({
      type: 'value' as const,
      gridIndex,
      axisLine: getAxisLineStyle(false),
      axisLabel: {
        ...getAxisLabelStyle(),
        showMinLabel: false,
        showMaxLabel: true,
        formatter: (value: number) => Math.round(value).toLocaleString('zh-CN')
      },
      splitLine: getSplitLineStyle()
    })),
    series
  }
}
