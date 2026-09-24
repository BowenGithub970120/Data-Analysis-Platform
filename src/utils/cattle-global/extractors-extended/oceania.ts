/**
 * 澳大利亚与新西兰 extractor（AUS 州肉产 / 出口价格指数 / 屠宰 vs 肉产；NZ 周度屠宰按类型 / 按类型×地区）
 *
 * 从 extractors-extended.ts（1941 行单体）按国别/主题拆分而来，对外 API 不变：
 * 原文件已退化为 barrel，下游 import 无需改动。
 */

import type {
  AusPriceIdxItem,
  AusSlaughterVsMeatSeries,
  CountryId,
  NzSlaughterItem,
  ProductionStackItem,
  StateMeatProdItem
} from '@/types/cattle-global'
import { normDate, num, sortByDate, tblR } from '../helpers'

export function extractStateMeatProd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): StateMeatProdItem[] {
  if (countryId !== 'australia') return []
  const t = tblR(tables, 'aus_meat_prod_v2').filter(
    (r) => r.lstock_meat === 'Beef' && r.state !== 'Australia'
  )
  const out: StateMeatProdItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.period || '')),
      state: String(r.state || 'Unknown'),
      value: num(r.value)
    })
  }
  return out
}

/** 33. AUS 出口价格指数（aus_export_price_idx 已部分被 extractPriceTrend 复用；这里返回全部指标）*/
export function extractAusExportPriceIdx(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): AusPriceIdxItem[] {
  if (countryId !== 'australia') return []
  const t = tblR(tables, 'aus_export_price_idx').filter((r) => r.measure === 'Index Number')
  const out: AusPriceIdxItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.period || '')),
      index: String(r.index_desc || r.index || 'Unknown'),
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

/** 34. NZ 周度屠宰按 type（nz_weekly_slaughter 7 种 type）*/
export function extractNzSlaughterByType(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): NzSlaughterItem[] {
  if (countryId !== 'new_zealand') return []
  // 只保留牛类（Steer/Heifer/Cow/Bull/Calf/Bobby Veal/Total Beef）—— 排除羊/鹿/马/山羊
  const cattleTypes = new Set([
    'Steer',
    'Heifer',
    'Cow',
    'Bull',
    'Calf',
    'Bobby Veal',
    'Total Beef'
  ])
  const t = tblR(tables, 'nz_weekly_slaughter').filter(
    (r) => r.area === 'National' && r.category === 'Main' && cattleTypes.has(r.type as string)
  )
  const out: NzSlaughterItem[] = []
  for (const r of t) {
    const season = String(r.season || '')
    const week = String(r.week || '').padStart(2, '0')
    if (!season || !week) continue
    // NZ 屠宰季从 10 月开始：season='2024-2025' 起始年=2024, W01≈10月第1周
    const startYear = parseInt(season.split('-')[0]) || 2000
    const weekNum = parseInt(String(r.week)) || 1
    // 10月1日 + (weekNum-1)*7 天 → YYYY-MM-DD
    const d = new Date(startYear, 9, 1 + (weekNum - 1) * 7) // month=9 = 10月
    const dateStr = d.toISOString().slice(0, 10)
    out.push({
      date: dateStr,
      type: String(r.type),
      area: String(r.area),
      thisperiod: num(r.thisperiod)
    })
  }
  return out
}

/** 35. EU 肉品产量多指标（euro_meat_prod 仅保留牛肉，按 meat_zh × year）*/
export function extractAusSlaughterVsMeat(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): AusSlaughterVsMeatSeries {
  if (countryId !== 'australia')
    return {
      slaughter: { name: '屠宰量（头）', data: [] },
      production: { name: '牛肉产量（吨）', data: [] }
    }
  const sl = tblR(tables, 'aus_slaughter_v2').filter(
    (r) => r.lstock_slaught === 'Cattle (excl. calves)' && r.state === 'Australia'
  )
  const mp = tblR(tables, 'aus_meat_prod_v2').filter(
    (r) => r.lstock_meat === 'Beef' && r.state === 'Australia'
  )
  const slBy: Record<string, number> = {}
  for (const r of sl) {
    const k = normDate(r.period as string)
    if (!k) continue
    slBy[k] = (slBy[k] || 0) + num(r.value) * 1000
  }
  const mpBy: Record<string, number> = {}
  for (const r of mp) {
    const k = normDate(r.period as string)
    if (!k) continue
    mpBy[k] = (mpBy[k] || 0) + num(r.value)
  }
  const allKeys = Array.from(new Set([...Object.keys(slBy), ...Object.keys(mpBy)])).sort()
  if (!allKeys.length)
    return {
      slaughter: { name: '屠宰量（头）', data: [] },
      production: { name: '牛肉产量（吨）', data: [] }
    }
  return {
    slaughter: {
      name: '屠宰量（头）',
      data: allKeys.map((k) => ({ date: k, value: slBy[k] || 0 }))
    },
    production: {
      name: '牛肉产量（吨）',
      data: allKeys.map((k) => ({ date: k, value: mpBy[k] || 0 }))
    }
  }
}

/** 51. NZL 周度屠宰（按类型：牛）*/
export function extractNzSlaughterByTypeAndArea(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionStackItem[] {
  if (countryId !== 'new_zealand') return []
  // 列说明：season='2025-2026' + week=1-52 + type=Steer/Heifer/Cow/Bull/Total Beef/Bobby Veal
  // 排除 pig/sheep/deer/horse/goat —— 只保留 cattle
  const cattleTypes = new Set(['Steer', 'Heifer', 'Cow', 'Bull', 'Total Beef', 'Bobby Veal'])
  const t = tblR(tables, 'nz_weekly_slaughter').filter(
    (r) => cattleTypes.has(r.type as string) && r.area === 'National' && r.category === 'Main'
  )
  // 按 (season-Wxx) × type 聚合
  const byWeek = new Map<string, Record<string, number>>()
  for (const r of t) {
    const season = String(r.season || '')
    const week = String(r.week || '').padStart(2, '0')
    if (!season || !week) continue
    // NZ 屠宰季从 10 月开始：season='2024-2025' 起始年=2024, W01≈10月第1周
    const startYear = parseInt(season.split('-')[0]) || 2000
    const weekNum = parseInt(String(r.week)) || 1
    const d = new Date(startYear, 9, 1 + (weekNum - 1) * 7) // month=9 = 10月
    const k = d.toISOString().slice(0, 10)
    if (!byWeek.has(k)) byWeek.set(k, {})
    const type = String(r.type || 'Other')
    byWeek.get(k)![type] = (byWeek.get(k)![type] || 0) + num(r.thisperiod)
  }
  return sortByDate(
    Array.from(byWeek.entries()).map(([date, categories]) => ({ date, categories }))
  )
}

/** 52. EU 猪屠宰（euro_slaughter）— 不用（用户要求"不要猪羊"）*/

/** 53. EU 猪存栏（euro_pig_herds）— 不用（用户要求"不要猪羊"）*/
