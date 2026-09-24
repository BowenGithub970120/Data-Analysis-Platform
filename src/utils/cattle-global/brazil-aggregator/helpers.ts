/**
 * 巴西聚合的通用取值工具：IPEA 月度/分品类序列构造、葡语季度标签解析。
 *
 * 从 brazil-aggregator.ts（1527 行单体）拆分而来。
 */

import type { PricePoint, PriceSeries } from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate } from '../helpers'

export function ipeaMonthlySeries(tables: Record<string, unknown[]>, name: string): PricePoint[] {
  const t = tbl(tables, name)
  if (!t || !t.length) return []
  const out: PricePoint[] = []
  for (const r of t) {
    if (r.value == null) continue
    const d = String(r.refdate || '').slice(0, 10)
    if (!d) continue
    out.push({ date: d, value: num(r.value) })
  }
  return sortByDate(out)
}

/** 取 IPEA 月度表按品类拆分为多条 PriceSeries（共用 x 轴） */
export function ipeaCategorySeries(
  tables: Record<string, unknown[]>,
  prefix: string,
  suffixMap: Record<string, string>
): PriceSeries[] {
  const series: PriceSeries[] = []
  for (const [suffix, name] of Object.entries(suffixMap)) {
    const t = ipeaMonthlySeries(tables, `${prefix}${suffix}`)
    if (t.length > 0) series.push({ name, data: t, unit: '', frequency: '日度', source: 'IPEA' })
  }
  return series
}

/** 解析 "1º trimestre 2024" → 2024-Q1 → 2024-03-01（季度末月） */
export function parsePtQuarter(s: string): string {
  if (!s) return ''
  const m = String(s).match(/(\d+)[ºo°]?\s*trimestre\s*(\d{4})/i)
  if (!m) return String(s).slice(0, 10)
  const q = parseInt(m[1], 10)
  const y = m[2]
  const month = q * 3
  return normDate(`${y}-${String(month).padStart(2, '0')}`)
}

/** 解析 "1º trimestre 1997" → 季度末（用于按年排序时的截止） */
export function _parsePtQuarterEnd(s: string): string {
  if (!s) return ''
  const m = String(s).match(/(\d+)[ºo°]?\s*trimestre\s*(\d{4})/i)
  if (!m) return ''
  const q = parseInt(m[1], 10)
  const y = m[2]
  const month = q * 3
  return normDate(`${y}-${String(month).padStart(2, '0')}-28`)
}

/** 从 ibge_slaughter_monthly 构建全国屠宰总量序列 */
