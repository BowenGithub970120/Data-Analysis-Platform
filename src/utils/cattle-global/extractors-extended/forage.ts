/**
 * FAO 饲料原料价格（USD/吨 生产者价格 + PPI 指数）
 *
 * 从 extractors-extended.ts（1941 行单体）按国别/主题拆分而来，对外 API 不变：
 * 原文件已退化为 barrel，下游 import 无需改动。
 */

import type { CountryId, PriceSeries } from '@/types/cattle-global'
import { normDate, num, sortByDate, tblR } from '../helpers'
import { resolveFaoItemName } from '../fao-item-dict'

// ═══════════════════════════════════════════════════════════════════════════
// 55. FAO 饲料原料价格（玉米/大豆/小麦/大麦/燕麦/高粱）
// ═══════════════════════════════════════════════════════════════════════════

/** FAO 饲料原料品种列表 */
const FORAGE_ITEMS = ['Maize (corn)', 'Soya beans', 'Wheat', 'Barley', 'Oats', 'Sorghum'] as const

/** 国家ID → FAO area 字段映射 */
const COUNTRY_AREA_MAP: Record<string, string> = {
  brazil: 'Brazil',
  argentina: 'Argentina',
  uruguay: 'Uruguay',
  usa: 'United States of America',
  canada: 'Canada',
  australia: 'Australia',
  new_zealand: 'New Zealand'
}

/** 提取 FAO 饲料原料生产者价格 (USD/tonne) */
export function extractForagePriceUsd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
  if (!faoRaw.length) return []
  const area = COUNTRY_AREA_MAP[countryId]
  if (!area) return []

  const rows = faoRaw.filter(
    (r) =>
      r.area === area &&
      FORAGE_ITEMS.includes(r.item as (typeof FORAGE_ITEMS)[number]) &&
      r.element === 'Producer Price (USD/tonne)'
  )

  const itemMap = new Map<string, { date: string; value: number }[]>()
  for (const r of rows) {
    const v = num(r.value)
    if (v <= 0) continue
    const year = String(r.year || '')
    if (!year) continue
    if (!itemMap.has(r.item as string)) itemMap.set(r.item as string, [])
    itemMap.get(r.item as string)!.push({ date: normDate(year), value: v })
  }

  const series: PriceSeries[] = []
  for (const [item, data] of itemMap) {
    if (data.length > 0) {
      series.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: 'USD/tonne',
        frequency: '年度',
        source: 'FAO'
      })
    }
  }
  return series
}

/** 提取 FAO 饲料原料价格指数 (PPI) */
export function extractForagePricePpi(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
  if (!faoRaw.length) return []
  const area = COUNTRY_AREA_MAP[countryId]
  if (!area) return []

  const rows = faoRaw.filter(
    (r) =>
      r.area === area &&
      FORAGE_ITEMS.includes(r.item as (typeof FORAGE_ITEMS)[number]) &&
      r.element === 'Producer Price Index (2014-2016 = 100)'
  )

  const itemMap = new Map<string, { date: string; value: number }[]>()
  for (const r of rows) {
    const v = num(r.value)
    if (v <= 0) continue
    const year = String(r.year || '')
    if (!year) continue
    if (!itemMap.has(r.item as string)) itemMap.set(r.item as string, [])
    itemMap.get(r.item as string)!.push({ date: normDate(year), value: v })
  }

  const series: PriceSeries[] = []
  for (const [item, data] of itemMap) {
    if (data.length > 0) {
      series.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: '指数',
        frequency: '年度',
        source: 'FAO'
      })
    }
  }
  return series
}
