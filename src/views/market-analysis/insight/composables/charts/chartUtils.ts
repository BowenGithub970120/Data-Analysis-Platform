/**
 * chartUtils.ts
 * 图表共享工具函数 + 类型定义
 * 被 3 个图表模块与诊断图表构建器共用
 */
import type { EChartsCoreOption } from '@/plugins/echarts'
import type {
  MarketInsightChartRow,
  MarketInsightForecastBreakdownRow as _MarketInsightForecastBreakdownRow,
  MarketInsightSeriesDecomposition as _MarketInsightSeriesDecomposition,
  MarketInsightSummary as _MarketInsightSummary
} from '@/api/market/market-insight'
import type { MarketInsightBackcastRow as _MarketInsightBackcastRow } from '@/api/market/market-insight'
import {
  SERIES_LABELS,
  SERIES_COLORS,
  COUNTRY_KEYS,
  RECONCILIATION_ALGORITHMS,
  type ReconciliationAlgorithm
} from '../useInsightState'
import { chartToken } from '../chartTokens'

// ── ECharts 通用类型 ─────────────────────────────────────────
export interface TooltipParam {
  axisValue?: string
  name?: string
  seriesName?: string
  seriesIndex?: number
  marker?: string
  value: number | null | undefined
}

export interface SeriesItem {
  name: string
  type: string
  smooth?: boolean
  showSymbol?: boolean
  symbolSize?: number
  connectNulls?: boolean
  legendHoverLink?: boolean
  showInLegend?: boolean
  tooltip?: { show: boolean }
  lineStyle?: { width?: number; color?: string; type?: string; opacity?: number }
  itemStyle?: { color: string }
  emphasis?: { focus: string }
  areaStyle?: { color: string; opacity?: number }
  data: (number | null)[]
  stack?: string
  barWidth?: number | string
  barGap?: string
  xAxisIndex?: number
  yAxisIndex?: number
}

export { SERIES_LABELS, SERIES_COLORS, COUNTRY_KEYS }
export type { EChartsCoreOption }

// ── 数据辅助函数 ──────────────────────────────────────────────

/**
 * 计算"targetMonth + horizon"对应的 YYYY-MM（最远预测月份）。
 * 例：target=2026-05, horizon=3 → 2026-08（3 期预测：06/07/08）
 */
export function computeMaxForecastMonth(targetMonth: string, horizon: number): string {
  if (!/^\d{4}-\d{2}$/.test(targetMonth)) return targetMonth
  const [yStr, mStr] = targetMonth.split('-')
  const year = parseInt(yStr, 10)
  const month = parseInt(mStr, 10) - 1 // 0-based
  const totalMonths = year * 12 + month + horizon
  const newYear = Math.floor(totalMonths / 12)
  const newMonth = (totalMonths % 12) + 1
  return `${newYear}-${String(newMonth).padStart(2, '0')}`
}

/**
 * 前端 historyWindow 过滤：确保图表显示的历史数据范围与设置一致。
 */
export function filterByHistoryWindow<
  T extends { month: string; actual?: number | null; forecast?: number | null }
>(rows: T[], historyWindow: number, normalizeMonthText: (m: string) => string): T[] {
  const normalizedRows = rows.map((row) => ({
    ...row,
    month: normalizeMonthText(row.month) || row.month
  }))
  const window = Math.max(1, historyWindow || 18)
  const actualMonths = normalizedRows
    .filter((r) => r.actual !== null && r.actual !== undefined)
    .map((r) => r.month)
    .sort()
  if (actualMonths.length <= window) return normalizedRows
  const cutoffMonth = actualMonths[actualMonths.length - window]
  return normalizedRows.filter((r) => {
    if (r.actual !== null && r.actual !== undefined) {
      return r.month >= cutoffMonth
    }
    return r.month >= cutoffMonth
  })
}

/**
 * 为单个 series 生成 ECharts line series：
 *   实际值（实线） + 拟合值（实线，不同颜色） + 预测值（虚线）
 */
export function buildLineTriplet(
  seriesKey: string,
  months: string[],
  timeline: { month: string; actual: number | null; forecast: number | null }[],
  opts: { lineWidth?: number; showFitted?: boolean } = {}
): SeriesItem[] {
  const color = SERIES_COLORS[seriesKey] || chartToken('--art-gray-500')
  const label = SERIES_LABELS[seriesKey] || seriesKey
  const { lineWidth = 2.5, showFitted = true } = opts

  const fittedColor =
    seriesKey === 'total_import'
      ? chartToken('--art-success')
      : `color-mix(in srgb, ${color} 60%, transparent)`

  const pointMap = new Map(timeline.map((p) => [p.month, p]))

  // 找到预测起始点
  let forecastStartIdx = -1
  for (let i = 0; i < months.length; i++) {
    const p = pointMap.get(months[i])
    if (
      p &&
      (p.actual === null || p.actual === undefined) &&
      p.forecast !== null &&
      p.forecast !== undefined
    ) {
      forecastStartIdx = i
      break
    }
  }

  const bridgeIdx = forecastStartIdx > 0 ? forecastStartIdx - 1 : -1

  const actualData = months.map((m, i) => {
    const p = pointMap.get(m)
    if (!p || p.actual === null || p.actual === undefined) return null
    return bridgeIdx < 0 ? p.actual : i <= bridgeIdx ? p.actual : null
  })

  const fittedData = months.map((m, i) => {
    const p = pointMap.get(m)
    if (!p || p.forecast === null || p.forecast === undefined) return null
    return bridgeIdx < 0 ? p.forecast : i <= bridgeIdx ? p.forecast : null
  })

  const forecastData = months.map((m, i) => {
    if (i === bridgeIdx) return null // 桥接点置 null，由 connectNulls 跳过连接前后
    const p = pointMap.get(m)
    if (!p || p.forecast === null || p.forecast === undefined) return null
    return bridgeIdx < 0 ? null : i > bridgeIdx ? p.forecast : null
  })

  const actualSeries: SeriesItem = {
    name: label,
    type: 'line',
    smooth: true,
    showSymbol: false,
    connectNulls: false,
    lineStyle: { width: lineWidth, color },
    itemStyle: { color },
    emphasis: { focus: 'series' },
    data: actualData
  }

  const fittedLabel = `${label}（拟合）`
  const forecastLabel = `${label}（预测）`
  const fittedSeries: SeriesItem = {
    name: fittedLabel,
    type: 'line',
    smooth: true,
    showSymbol: false,
    connectNulls: true,
    showInLegend: false,
    lineStyle: { width: lineWidth, color: fittedColor },
    itemStyle: { color: fittedColor },
    emphasis: { focus: 'series' },
    data: showFitted ? fittedData : Array(fittedData.length).fill(null)
  }

  const forecastSeries: SeriesItem = {
    name: forecastLabel,
    type: 'line',
    smooth: true,
    showSymbol: true,
    symbolSize: 5,
    connectNulls: true,
    legendHoverLink: false,
    tooltip: { show: true },
    lineStyle: { width: lineWidth, color, type: 'dashed' },
    itemStyle: { color },
    emphasis: { focus: 'series' },
    data: forecastData
  }

  return [actualSeries, fittedSeries, forecastSeries]
}

/**
 * buildSeriesTimeline: 从 store 数据构建某个 series 的时间线
 * 提取为独立函数，接收 store + formatters 作为参数
 */
export function buildSeriesTimeline(
  seriesKey: string,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store: any,
  formatters: {
    normalizeMonthText: (m: string) => string
    buildMonthRangeFromList: (months: string[]) => string[]
  },
  opts?: { historyWindowOverride?: number }
): { month: string; actual: number | null; forecast: number | null }[] {
  const { normalizeMonthText, buildMonthRangeFromList } = formatters
  const effectiveHistoryWindow = opts?.historyWindowOverride ?? (store.historyWindow || 18)
  const latestActualMonth =
    store.summary?.quality?.month_end_end?.slice(0, 7) ||
    store.summary?.quality?.raw_end?.slice(0, 7) ||
    ''
  const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string
  const isHistoryTarget = !!(
    latestActualMonth &&
    currentTargetMonth &&
    currentTargetMonth <= latestActualMonth
  )

  if (seriesKey === 'total_import') {
    const horizon = Math.max(1, store.forecastHorizon || 1)
    const rows = store.totalSeriesRows
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      .map((row: any) => ({
        month: normalizeMonthText(row.month) || row.month,
        actual: row.actual ?? null,
        forecast: row.forecast ?? null
      }))
      .filter((row: { month: string; actual: number | null; forecast: number | null }) => {
        if (row.actual !== null && row.actual !== undefined) {
          return true
        }
        if (row.forecast !== null && row.forecast !== undefined) {
          if (currentTargetMonth) {
            const horizonCap = computeMaxForecastMonth(currentTargetMonth, horizon)
            if (row.month > horizonCap) return false
          }
          return true
        }
        return false
      })

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    store.forecastTimelineRows.forEach((row: any) => {
      const month = normalizeMonthText(row.month) || row.month
      if (row.country === 'total_import') {
        if (currentTargetMonth) {
          const horizonCap = computeMaxForecastMonth(currentTargetMonth, horizon)
          if (month > horizonCap) return
        }
        const existing = rows.find((r: { month: string }) => r.month === month)
        if (existing) {
          existing.forecast = row.forecast_value ?? null
        } else if (row.forecast_value !== null) {
          rows.push({ month, actual: null, forecast: row.forecast_value })
        }
      }
    })

    if (isHistoryTarget && currentTargetMonth) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const backcastHit = store.backcastRows.find((r: any) => r.target_month === currentTargetMonth)
      if (backcastHit?.forecast_value != null) {
        const existing = rows.find((r: { month: string }) => r.month === currentTargetMonth)
        if (existing) {
          existing.forecast = backcastHit.forecast_value
        } else {
          rows.push({
            month: currentTargetMonth,
            actual: null,
            forecast: backcastHit.forecast_value
          })
          rows.sort((a: { month: string }, b: { month: string }) => a.month.localeCompare(b.month))
        }
      }
    }
    return filterByHistoryWindow(rows, effectiveHistoryWindow, normalizeMonthText)
  }

  const forecastMap = new Map<string, number | null>()
  const countryHorizonCap = computeMaxForecastMonth(
    currentTargetMonth,
    Math.max(1, store.forecastHorizon || 1)
  )
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store.forecastTimelineRows.forEach((row: any) => {
    const month = normalizeMonthText(row.month) || row.month
    if (row.country === seriesKey) {
      if (currentTargetMonth && month > countryHorizonCap) return
      forecastMap.set(month, row.forecast_value ?? null)
    }
  })

  // countryStructureRows 后端把历史实际值与预测值合并输出，未区分 actual/forecast。
  // 因此只有当月不在 forecastMap 中时才视为历史实际值，否则会让预测月份也被当成 actual，
  // 造成“预测区出现两个重复值”的 tooltip 重复。
  const forecastMonths = new Set(forecastMap.keys())
  const historyMap = new Map<string, number | null>()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  store.countryStructureRows.forEach((row: any) => {
    const value = row[seriesKey as keyof MarketInsightChartRow]
    const month = normalizeMonthText(row.month) || row.month
    if (forecastMonths.has(month)) return
    if (typeof value === 'number' || value === null) {
      historyMap.set(month, value as number | null)
    }
  })

  const months = buildMonthRangeFromList(
    Array.from(new Set([...historyMap.keys(), ...forecastMap.keys()]))
  )
  const allRows = months.map((month) => ({
    month,
    actual: historyMap.has(month) ? (historyMap.get(month) ?? null) : null,
    forecast: forecastMap.has(month) ? (forecastMap.get(month) ?? null) : null
  }))
  return filterByHistoryWindow(allRows, effectiveHistoryWindow, normalizeMonthText)
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function hasCountrySeriesData(store: any, key: string): boolean {
  return store.countryStructureRows.some(
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    (row: any) => row[key as keyof MarketInsightChartRow] !== undefined
  )
}

/**
 * 构建层次调和双线：拟合值线（历史区间绿色虚线）+ 预测值线（未来一个点）
 * @param algo - 调和算法 key
 * @param historyMonths - 调和历史月份标签
 * @param reconciledHistoryTotal - 调和历史总量序列
 * @param reconciledTotal - 调和后总量预测值（单个 float）
 * @param buLastMonth - Bottom-Up 最后一个有实际值的月份
 * @param forecastMonth - 预测目标月份
 * @returns ECharts series 数组（最多两条线）
 */
export function buildReconciliationLines(
  algo: ReconciliationAlgorithm,
  historyMonths: string[],
  reconciledHistoryTotal: number[],
  reconciledTotal: number | null,
  buLastMonth: string,
  _forecastMonth: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): any[] {
  if (!historyMonths.length || reconciledTotal === null) return []

  const config = RECONCILIATION_ALGORITHMS[algo]
  const algoLabel = config?.label ?? algo

  // 找到 buLastMonth 在 historyMonths 中的索引
  const splitIdx = historyMonths.indexOf(buLastMonth)

  // 拟合值线：历史区间绿色虚线（到 buLastMonth 为止）
  const fittedData = historyMonths.map((_month, i) => {
    if (splitIdx < 0 || i <= splitIdx) return reconciledHistoryTotal[i] ?? null
    return '-'
  })

  // 预测值线：全 null + 未来预测月一个点
  const forecastData: (number | null | string)[] = historyMonths.map(() => '-')
  forecastData.push(reconciledTotal)

  return [
    {
      name: `调和拟合值 (${algoLabel})`,
      type: 'line',
      data: fittedData,
      lineStyle: { color: chartToken('--chart-2'), width: 2, type: 'dashed' },
      itemStyle: { color: chartToken('--chart-2') },
      symbol: 'none',
      smooth: false,
      showInLegend: true,
      legendHoverLink: true,
      z: 5,
      tooltip: {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        valueFormatter: (value: any) =>
          value != null ? `${Number(value).toLocaleString('zh-CN')} 吨` : '-'
      }
    },
    {
      name: `调和预测值 (${algoLabel})`,
      type: 'line',
      data: forecastData,
      lineStyle: { color: chartToken('--art-success'), width: 3, type: 'dashed' },
      itemStyle: { color: chartToken('--art-success') },
      symbol: 'diamond',
      symbolSize: 10,
      smooth: false,
      showInLegend: true,
      legendHoverLink: true,
      z: 6,
      tooltip: {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        valueFormatter: (value: any) =>
          value != null ? `${Number(value).toLocaleString('zh-CN')} 吨` : '-'
      }
    }
  ]
}
