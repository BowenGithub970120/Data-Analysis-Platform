/**
 * useBeefMarketAnalysis 拆分模块 — 序列对齐与统计工具
 */
import type { MacroTimeSeries } from './types'

/**
 * 将 factorName 对应的时间序列对齐到统一日期轴
 */
export function alignSeries(
  dates: string[],
  series: MacroTimeSeries | undefined
): (number | null)[] {
  if (!series) return dates.map(() => null)
  const valueMap = new Map<string, number | null>()
  series.dates.forEach((d, i) => {
    const key = d?.substring(0, 10) // 截取到日期
    valueMap.set(key, series.values[i] ?? null)
  })
  return dates.map((d) => {
    const key = d?.substring(0, 10)
    const v = valueMap.get(key)
    return v !== undefined ? v : null
  })
}

/** 取中位数（中间价） */
export function medianOf(values: number[]): number {
  if (!values.length) return 0
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  if (sorted.length % 2 === 0) return (sorted[mid - 1] + sorted[mid]) / 2
  return sorted[mid]
}
