/**
 * Japan e-Stat 数据提取器
 * ===================
 * 从后端 API 响应（源 DB 查询结果）中提取 Japan e-Stat 数据，
 * 转换为前端可视化所需的结构。
 *
 * 对应后端 adapter: japan_estat.py
 * 数据表:
 *   - japan_estat_slaughter  (屠宰)
 *   - japan_estat_production (生产)
 *   - japan_estat_price      (价格)
 *   - japan_estat_inventory  (存栏)
 *   - japan_estat_trade      (贸易)
 *
 * 数据来源: e-Stat API v3.0 (MAFF 畜产统计)
 */

import type {
  JapanEstatSlaughterItem,
  JapanEstatProductionItem,
  JapanEstatPriceItem,
  JapanEstatInventoryItem,
  JapanEstatTradeItem,
  JapanEstatPriceSeries,
  JapanEstatSlaughterStack,
  PricePoint,
  ProductionItem,
  ProductionStackItem,
  TradeFlowItem,
} from '@/types/cattle-global'
import { tbl, num, sortByDate, normDate } from './helpers'

// ── 屠宰数据提取 ──

/**
 * 提取屠宰时间序列（折线图用）。
 * 从 japan_estat_slaughter 表中提取全国汇总数据，
 * 按类别（肉用牛 / 乳用牛）分组。
 */
export function extractEstatSlaughter(
  tables: Record<string, any[]>
): ProductionItem[] {
  const t = tbl(tables, 'japan_estat_slaughter')
  if (!t.length) return []

  return sortByDate(
    t
      .filter((r) => r.area === '全国' || !r.area)
      .map((r) => ({
        date: normDate(String(r.date || '').slice(0, 7)),
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000, // kg → 吨
        inventory: 0,
      }))
  )
}

/**
 * 提取屠宰按品类堆叠数据（堆叠柱状图用）。
 * 返回按 category 分组的堆叠数据。
 */
export function extractEstatSlaughterStack(
  tables: Record<string, any[]>
): ProductionStackItem[] {
  const t = tbl(tables, 'japan_estat_slaughter')
  if (!t.length) return []

  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    if (r.area !== '全国' && r.area) continue
    const d = normDate(String(r.date || '').slice(0, 7))
    if (!d) continue
    if (!byDate[d]) byDate[d] = {}
    const cat = r.category || '計'
    byDate[d][cat] = (byDate[d][cat] || 0) + num(r.head_count)
  }

  return Object.entries(byDate)
    .map(([date, cats]) => ({ date, categories: cats }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

// ── 生产数据提取 ──

/**
 * 提取生产时间序列。
 * 从 japan_estat_production 表中提取全国汇总的生产数据。
 */
export function extractEstatProduction(
  tables: Record<string, any[]>
): ProductionItem[] {
  // 优先使用 e-Stat 生产表（japan_estat_production）
  const estat = tbl(tables, 'japan_estat_production')
  if (estat.length) {
    return sortByDate(
      estat
        .filter((r) => r.area === '全国' || !r.area)
        .map((r) => ({
          date: normDate(String(r.date || '').slice(0, 7)),
          slaughter: 0,
          production: num(r.production_kg) / 1000, // kg → 吨
          inventory: 0,
        }))
    )
  }

  // 回退：MAFF japan_production（当前 cattle_japan.db 仅此表存在）
  // production = carcass_weight_kg / 1000（吨），head = head_count
  const t = tbl(tables, 'japan_production')
  if (t.length) {
    return sortByDate(
      t.map((r) => ({
        date: normDate(String(r.date || '').slice(0, 7)),
        // head_count 存入 slaughter 字段（与日本屠宰分支口径一致，保留 head 信息）
        slaughter: num(r.head_count),
        production: num(r.carcass_weight_kg) / 1000, // kg → 吨
        inventory: 0,
      }))
    )
  }

  return []
}

/**
 * 提取生产按品类堆叠数据。
 */
export function extractEstatProductionStack(
  tables: Record<string, any[]>
): ProductionStackItem[] {
  const t = tbl(tables, 'japan_estat_production')
  if (!t.length) return []

  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    if (r.area !== '全国' && r.area) continue
    const d = normDate(String(r.date || '').slice(0, 7))
    if (!d) continue
    if (!byDate[d]) byDate[d] = {}
    const cat = r.category || '牛肉'
    byDate[d][cat] = (byDate[d][cat] || 0) + num(r.production_kg)
  }

  return Object.entries(byDate)
    .map(([date, cats]) => ({ date, categories: cats }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

// ── 价格数据提取 ──

/**
 * 提取价格多线数据。
 * 从 japan_estat_price 表中按 category 分组提取价格序列。
 *
 * 返回格式：PriceSeries[]，每个 category 一条折线。
 */
export function extractEstatPrices(
  tables: Record<string, any[]>
): JapanEstatPriceSeries[] {
  const t = tbl(tables, 'japan_estat_price')
  if (!t.length) return []

  const series: JapanEstatPriceSeries[] = []

  // 按 category 分组
  const byCategory = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    if (r.area !== '全国' && r.area) continue
    const cat = r.category || '和牛枝肉'
    if (!byCategory.has(cat)) byCategory.set(cat, [])
    const v = num(r.price_jpy_per_kg)
    if (v > 0) {
      byCategory.get(cat)!.push({
        date: normDate(r.date),
        value: v,
      })
    }
  }

  for (const [name, data] of byCategory) {
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name,
      data,
      unit: 'JPY/kg',
      frequency: '月度',
      source: 'e-Stat/MAFF',
    })
  }

  return series
}

/**
 * 提取价格简单时间序列（PricePoint 格式，用于价格趋势图）。
 */
export function extractEstatPricePoints(
  tables: Record<string, any[]>
): PricePoint[] {
  const t = tbl(tables, 'japan_estat_price')
  if (!t.length) return []

  return t
    .filter((r) => r.area === '全国' || !r.area)
    .map((r) => ({
      date: normDate(r.date),
      value: num(r.price_jpy_per_kg),
    }))
    .filter((p) => p.value > 0)
    .sort((a, b) => a.date.localeCompare(b.date))
}

// ── 存栏数据提取 ──

/**
 * 提取存栏时间序列。
 * 从 japan_estat_inventory 表中提取全国存栏数据。
 */
export function extractEstatInventory(
  tables: Record<string, any[]>
): ProductionItem[] {
  const t = tbl(tables, 'japan_estat_inventory')
  if (!t.length) return []

  return sortByDate(
    t
      .filter((r) => r.area === '全国' || !r.area)
      .map((r) => ({
        date: normDate(String(r.date || '').slice(0, 7)),
        slaughter: 0,
        production: 0,
        inventory: num(r.head_count),
      }))
  )
}

/**
 * 提取存栏按品类堆叠数据。
 */
export function extractEstatInventoryStack(
  tables: Record<string, any[]>
): ProductionStackItem[] {
  const t = tbl(tables, 'japan_estat_inventory')
  if (!t.length) return []

  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    if (r.area !== '全国' && r.area) continue
    const d = normDate(String(r.date || '').slice(0, 7))
    if (!d) continue
    if (!byDate[d]) byDate[d] = {}
    const cat = r.category || '計'
    byDate[d][cat] = (byDate[d][cat] || 0) + num(r.head_count)
  }

  return Object.entries(byDate)
    .map(([date, cats]) => ({ date, categories: cats }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

// ── 贸易数据提取 ──

/**
 * 提取贸易流数据。
 * 从 japan_estat_trade 表中提取进口/出口数据。
 */
export function extractEstatTrade(
  tables: Record<string, any[]>
): TradeFlowItem[] {
  const t = tbl(tables, 'japan_estat_trade')
  if (!t.length) return []

  const byDate: Record<string, { imports: number; exports: number }> = {}
  for (const r of t) {
    const d = normDate(String(r.date || '').slice(0, 7))
    if (!d) continue
    if (!byDate[d]) byDate[d] = { imports: 0, exports: 0 }
    const kg = num(r.quantity_kg) / 1000 // kg → 吨
    if (r.flow === 'import') {
      byDate[d].imports += kg
    } else {
      byDate[d].exports += kg
    }
  }

  return Object.entries(byDate)
    .map(([date, vals]) => ({
      date,
      importVolume: vals.imports,
      exportVolume: vals.exports,
      importValue: 0,
      exportValue: 0,
    }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

/**
 * 提取贸易按伙伴堆叠数据（按 partner 分组）。
 */
export function extractEstatTradeByPartner(
  tables: Record<string, any[]>
): ProductionStackItem[] {
  const t = tbl(tables, 'japan_estat_trade')
  if (!t.length) return []

  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const d = normDate(String(r.date || '').slice(0, 7))
    if (!d) continue
    if (!byDate[d]) byDate[d] = {}
    const partner = r.partner || '其他'
    const kg = num(r.quantity_kg) / 1000 // kg → 吨
    byDate[d][partner] = (byDate[d][partner] || 0) + kg
  }

  return Object.entries(byDate)
    .map(([date, cats]) => ({ date, categories: cats }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

// ── 综合聚合 ──

/**
 * 提取 Japan e-Stat 所有可视化数据。
 * 一次调用返回所有图表所需的数据。
 */
export function extractJapanEstatAll(
  tables: Record<string, any[]>
): {
  slaughter: ProductionItem[]
  slaughterStack: ProductionStackItem[]
  production: ProductionItem[]
  productionStack: ProductionStackItem[]
  prices: JapanEstatPriceSeries[]
  pricePoints: PricePoint[]
  inventory: ProductionItem[]
  inventoryStack: ProductionStackItem[]
  trade: TradeFlowItem[]
  tradeByPartner: ProductionStackItem[]
} {
  return {
    slaughter: extractEstatSlaughter(tables),
    slaughterStack: extractEstatSlaughterStack(tables),
    production: extractEstatProduction(tables),
    productionStack: extractEstatProductionStack(tables),
    prices: extractEstatPrices(tables),
    pricePoints: extractEstatPricePoints(tables),
    inventory: extractEstatInventory(tables),
    inventoryStack: extractEstatInventoryStack(tables),
    trade: extractEstatTrade(tables),
    tradeByPartner: extractEstatTradeByPartner(tables),
  }
}
