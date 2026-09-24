/**
 * 加拿大专属 extractor（农场产品价格 / 饲料作物面积 / 种子压榨 / 联邦屠宰按品类 / 联邦周度屠宰）
 *
 * 从 extractors-extended.ts（1941 行单体）按国别/主题拆分而来，对外 API 不变：
 * 原文件已退化为 barrel，下游 import 无需改动。
 */

import type {
  CategoryBreakdownItem,
  CountryId,
  FarmPriceSeries,
  PriceSeries
} from '@/types/cattle-global'
import { normDate, num, sortByDate, tblR, type RawRow } from '../helpers'

/** 23. 加拿大农场产品价格（按 Farm_products 分组多线）
 *  farm_prices（原 statcan_farm_product_prices）没有 Canada 全国行，只有 10 省；按省平均 → 按 8 类产品
 *  之前的实现：10 省 × 8 类数据混在一起，再 slice(0,8) — 8 条曲线全是跨省跨月跳点，无法阅读
 *  修复：每个产品线 = 全国 10 省当月的算术平均值，得到 1 条干净的全国月度曲线
 */
export function extractFarmPrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): FarmPriceSeries[] {
  if (countryId !== 'canada') return []
  // 限定 10 省（无 Canada 全国行），按 (product, UOM) + month 分组 → 各省平均
  // 关键修复：不同 UOM（Dollars per hundredweight vs Dollars per kilolitre）不能混在一张图
  //   牛奶 (Dollars per kilolitre) 单位是体积，与百公斤活重完全不同量纲
  //   按 (product, UOM) 组合分图
  const t = tblR(tables, 'farm_prices')
  const sumByKey = new Map<string, Map<string, { sum: number; cnt: number }>>()
  for (const r of t) {
    const product = r.Farm_products || 'Unknown'
    const uom = String(r.UOM || 'Unknown')
    if (!uom) continue
    const ym = String(r.REF_DATE || '').slice(0, 7) // YYYY-MM
    if (!ym || ym.length < 7) continue
    const key = `${product}（${uom}）`
    if (!sumByKey.has(key)) sumByKey.set(key, new Map())
    const m = sumByKey.get(key)!
    if (!m.has(ym)) m.set(ym, { sum: 0, cnt: 0 })
    const cell = m.get(ym)!
    cell.sum += num(r.value)
    cell.cnt += 1
  }
  const series: FarmPriceSeries[] = []
  for (const [key, m] of sumByKey) {
    const data: { date: string; value: number }[] = []
    for (const [ym, cell] of m) {
      if (cell.cnt === 0) continue
      data.push({ date: `${ym}-01`, value: cell.sum / cell.cnt })
    }
    if (data.length >= 12) {
      // 至少 1 年数据才画（避免孤立点）
      // 提取 UOM 出来单独放 unit 字段
      const uomMatch = key.match(/（(.+?)）$/)
      const uom = uomMatch ? uomMatch[1] : 'CAD/百公斤'
      const productName = key.replace(/（.+?）$/, '')
      // 翻译为中文单位
      const unitZh =
        uom === 'Dollars per hundredweight'
          ? 'CAD/cwt'
          : uom === 'Dollars per kilolitre'
            ? 'CAD/千升'
            : uom
      series.push({
        name: productName,
        data: sortByDate(data),
        unit: unitZh
      })
    }
  }
  return series.slice(0, 8)
}

/** 25. 加拿大饲料作物种植面积（玉米/大豆/转基因，2017-2026 年度）
 *  用途：肉牛上游饲料背景，按 Type_of_crop 分组 4 类产品
 *  修复：原版把 8 种 Harvest_disposition（Seeded/Harvested/Yield/Production × 2 单位）混进同一条曲线
 *  正确做法：固定 Harvest_disposition='Seeded area (acres)' + GEO='Canada' 全国，按 Type_of_crop 分 4 条线
 */
export function extractCanadaCropAcreage(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'canada') return []
  // 过滤：加拿大全国 + 播种面积英亩（4 类 × 27 年 = 108 行）
  const t = tblR(tables, 'statcan_crop_acreage').filter(
    (r) => r.GEO === 'Canada' && r.Harvest_disposition === 'Seeded area (acres)'
  )
  const byCrop = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const name = String(r.Type_of_crop || 'Unknown')
    if (!byCrop.has(name)) byCrop.set(name, [])
    byCrop.get(name)!.push({ date: normDate(r.REF_DATE as string), value: num(r.value) })
  }
  const series: PriceSeries[] = []
  for (const [name, data] of byCrop) {
    if (data.length >= 5) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '英亩'
      })
    }
  }
  return series
}

/** 26. 加拿大种子压榨量（大豆/菜籽，2017-2025）
 *  用途：肉牛蛋白饲料背景，按 Commodity 分组
 *  修复：原版没过滤 GEO，把 Canada + United States 混在一起画；现限定 GEO='Canada'
 *  进一步过滤 Process='Seed crushed'（按"种子压榨量"语义；同表还有 Oil produced/Meal produced 副产品）
 */
export function extractCanadaSeedCrush(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'canada') return []
  const t = tblR(tables, 'statcan_seed_crush').filter(
    (r) => r.GEO === 'Canada' && r.Process === 'Seed crushed'
  )
  const byCom = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const name = String(r.Commodity || 'Unknown')
    const v = num(r.value)
    if (v === 0) continue // 0 值视为缺失（StatsCan 用 0 表示未披露）
    if (!byCom.has(name)) byCom.set(name, [])
    byCom.get(name)!.push({ date: normDate(r.REF_DATE as string), value: v })
  }
  const series: PriceSeries[] = []
  for (const [name, data] of byCom) {
    if (data.length >= 12) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '吨'
      })
    }
  }
  return series
}

/** 25. USA 奶业年度（1980-至今 13 个 data_item）*/
// ═══════════════════════════════════════════════════════════════════════════
// 65. CAN 联邦屠宰按品类拆分（AAFC canada_federal_slaughter_monthly）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * extractCanSlaughterByCategory — 从 canada_federal_slaughter_monthly 提取
 * 加拿大联邦屠宰按品类（Steers/Heifers/Cows/Bulls）拆分的时间序列。
 * 仅取 commodity_en='Cattle'（成年牛），排除 Calves。
 * 仅加拿大有值，其他国家返回 []。
 */
export function extractCanSlaughterByCategory(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CategoryBreakdownItem[] {
  if (countryId !== 'canada') return []
  const items: CategoryBreakdownItem[] = []
  const table = tables['canada_federal_slaughter_monthly'] as RawRow[]
  if (!table || !table.length) return items

  const CATEGORY_LABELS: Record<string, string> = {
    Steers: '阉牛',
    Heifers: '小母牛',
    Cows: '母牛',
    Bulls: '公牛',
    Calves: '犊牛'
  }

  for (const row of table) {
    if (row.commodity_en !== 'Cattle') continue // 仅成年牛
    const date = String(row.month) + '-01'
    items.push({
      date: normDate(date),
      category: CATEGORY_LABELS[String(row.category_en)] || String(row.category_en),
      head: num(row.head_count)
    })
  }
  return items
}

// ═══════════════════════════════════════════════════════════════════════════
// 65b. CAN 联邦周度屠宰（AAFC canada_federal_slaughter_weekly）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * extractCanWeeklySlaughter — 从 canada_federal_slaughter_weekly 提取加拿大联邦
 * 周度屠宰，按品类（阉牛/小母牛/母牛/公牛）拆分，仅取 commodity_en='Cattle'（成年牛）。
 *
 * ⚠️ 口径红线（2026-09-03）：上游 AAFC 周报 CSV（WeeklyRedMeatSlaughter_...）
 * **只有头数列 NumHd_NmbTetes，没有任何产肉量/重量列**；StatCan 全库 8267 个 cube
 * 中亦不存在周度或月度的加拿大牛肉产量表（唯一产肉量表 PID 32100125 为年度）。
 * 因此本函数**只输出 head（头），不得臆造 production / 产肉量系列**。
 * 仅加拿大有值，其他国家返回 []。
 */
export function extractCanWeeklySlaughter(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CategoryBreakdownItem[] {
  if (countryId !== 'canada') return []
  const items: CategoryBreakdownItem[] = []
  const table = tables['canada_federal_slaughter_weekly'] as RawRow[]
  if (!table || !table.length) return items

  const CATEGORY_LABELS: Record<string, string> = {
    Steers: '阉牛',
    Heifers: '小母牛',
    Cows: '母牛',
    Bulls: '公牛'
  }

  for (const row of table) {
    if (row.commodity_en !== 'Cattle') continue // 仅成年牛，排除 Calves
    const cat = String(row.category_en)
    if (!(cat in CATEGORY_LABELS)) continue
    const date = String(row.end_dt ?? '')
    if (!date) continue
    items.push({
      date: normDate(date),
      category: CATEGORY_LABELS[cat],
      head: num(row.head_count)
    })
  }
  return items
}
