/**
 * 英国专属抽取：零售价、胴体重与屠宰的分维度展开。
 *
 * 从 extractors-core.ts 拆分而来（该文件 2195 行，超出 1000 行门禁上限）。
 * 依赖方向单向：本模块只依赖 `../helpers` 与类型定义，不再回头依赖聚合层。
 */

import type { PricePoint, PriceSeries } from '@/types/cattle-global'

import { tblR, num, sortByDate, normDate } from '../helpers'

const CUT_NAME_CN: Record<string, string> = {
  'Beef braising steak': '牛腩（炖）',
  'Beef diced': '牛肉丁',
  'Beef fillet steak': '菲力牛排',
  'Beef lean mince': '瘦牛肉馅',
  'Beef roasting joint': '烤牛肉块',
  'Beef rump steak': '臀肉牛排',
  'Beef sirloin steak': '西冷牛排',
  'Beef standard mince': '标准牛肉馅'
}

export function extractUKRetailPrices(tables: Record<string, unknown[]>): PriceSeries[] {
  const t = tblR(tables, 'uk_retail_prices')
  if (!t.length) return []

  // 按 (cut_name, month) 聚合
  const byCutMonth: Record<string, Record<string, { sum: number; count: number }>> = {}
  for (const r of t) {
    const cut = String((r.cut_name as string) || '').trim()
    const d = String((r.date as string) || '').slice(0, 7)
    if (!cut || !d) continue
    if (!byCutMonth[cut]) byCutMonth[cut] = {}
    if (!byCutMonth[cut][d]) byCutMonth[cut][d] = { sum: 0, count: 0 }
    byCutMonth[cut][d].sum += num(r.price_gbp_per_kg)
    byCutMonth[cut][d].count += 1
  }

  const series: PriceSeries[] = []
  for (const [cut, byMonth] of Object.entries(byCutMonth)) {
    const data: PricePoint[] = Object.entries(byMonth).map(([date, vals]) => ({
      date: normDate(date),
      value: vals.count > 0 ? vals.sum / vals.count : 0
    }))
    if (data.length > 0) {
      series.push({
        name: CUT_NAME_CN[cut] || cut,
        data: sortByDate(data),
        unit: 'GBP/kg',
        frequency: '月度',
        source: 'AHDB/ONS'
      })
    }
  }
  return series
}

/**
 * extractUKDeadweightByDimension — 从 uk_deadweight_prices 表按指定维度
 * （europ_grade 或 region）分组，按月聚合均价（简单平均 price_p_per_kg），
 * 返回 PriceSeries[]。
 */

export function extractUKDeadweightByDimension(
  tables: Record<string, unknown[]>,
  dimension: 'europ_grade' | 'region'
): PriceSeries[] {
  const t = tblR(tables, 'uk_deadweight_prices')
  if (!t.length) return []

  // 按 (dimension_value, month) 聚合
  const byDimMonth: Record<string, Record<string, { sum: number; count: number }>> = {}
  for (const r of t) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
    const dimVal = String((r as any)[dimension] || '').trim()
    const d = String((r.date as string) || '').slice(0, 7)
    if (!dimVal || !d) continue
    if (!byDimMonth[dimVal]) byDimMonth[dimVal] = {}
    if (!byDimMonth[dimVal][d]) byDimMonth[dimVal][d] = { sum: 0, count: 0 }
    byDimMonth[dimVal][d].sum += num(r.price_p_per_kg)
    byDimMonth[dimVal][d].count += 1
  }

  const series: PriceSeries[] = []
  for (const [dimVal, byMonth] of Object.entries(byDimMonth)) {
    const data: PricePoint[] = Object.entries(byMonth).map(([date, vals]) => ({
      date: normDate(date),
      value: vals.count > 0 ? vals.sum / vals.count : 0
    }))
    if (data.length > 0) {
      series.push({
        name: dimVal,
        data: sortByDate(data),
        unit: 'GBP/kg',
        frequency: '月度',
        source: 'AHDB'
      })
    }
  }
  return series
}

/**
 * extractUKSlaughterByDimension — 从 uk_slaughterings 表按指定维度
 * （category 或 region）分组，按月聚合 head_count（求和），
 * 返回 PriceSeries[]（name 为分组值，value 为头数）。
 */

export function extractUKSlaughterByDimension(
  tables: Record<string, unknown[]>,
  dimension: 'category' | 'region'
): PriceSeries[] {
  const tAll = tblR(tables, 'uk_slaughterings')
  if (!tAll.length) return []
  // 按类别时仅取 UK 顶层数据，避免 GB/EW/SCT/NI 子区域重复求和
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const t = dimension === 'category' ? tAll.filter((r: any) => r.region === 'UK') : tAll

  // 按 (dimension_value, month) 聚合 head_count
  const byDimMonth: Record<string, Record<string, number>> = {}
  for (const r of t) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
    const dimVal = String((r as any)[dimension] || '').trim()
    const d = String((r.date as string) || '').slice(0, 7)
    if (!dimVal || !d) continue
    if (!byDimMonth[dimVal]) byDimMonth[dimVal] = {}
    byDimMonth[dimVal][d] = (byDimMonth[dimVal][d] || 0) + num(r.head_count)
  }

  const series: PriceSeries[] = []
  for (const [dimVal, byMonth] of Object.entries(byDimMonth)) {
    const data: PricePoint[] = Object.entries(byMonth).map(([date, total]) => ({
      date: normDate(date),
      value: total
    }))
    if (data.length > 0) {
      series.push({
        name: dimVal,
        data: sortByDate(data),
        unit: '头',
        frequency: '月度',
        source: 'Defra/AHDB'
      })
    }
  }
  return series
}

// ── GAP3：六国贸易维度抽取（按 destination/origin/product 聚合贸易额+量）──
