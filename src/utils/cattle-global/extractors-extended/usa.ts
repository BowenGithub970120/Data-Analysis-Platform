/**
 * USA 专属 extractor（奶业 / 批发价 / 肉类产量 / 育肥 / 母牛存栏 / 年度屠宰 / NASD 在栏 / PDSI 干旱 / AMS LMR）
 *
 * 从 extractors-extended.ts（1941 行单体）按国别/主题拆分而来，对外 API 不变：
 * 原文件已退化为 barrel，下游 import 无需改动。
 */

import type {
  CattleFeedingSeries,
  CountryId,
  DairyAnnualItem,
  DairyByStateItem,
  DairyMilkProdItem,
  DairySituationItem,
  DairySupplySeries,
  FeederSupplyItem,
  HeifersHerdItem,
  MeatStatSeries,
  ProductionStackItem,
  WholesalePriceSeries
} from '@/types/cattle-global'
import type { NassCattleOnFeedItem } from '@/types/cattle-global/country'
import { normDate, num, sortByDate, tblR } from '../helpers'
import type { AmsLmrCattlePricePoint, AmsLmrBoxedBeefPoint } from '@/types/cattle-global'
import type { AmsLmrCattlePriceRow, AmsLmrBoxedBeefRow } from '@/api/market/cattle-global'

export function extractDairyAnnual(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairyAnnualItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_annual')
  const out: DairyAnnualItem[] = []
  for (const r of t) {
    // 跳过 value 为 'NA' 的行（USDA 表示无数据），避免 num() 把 'NA' 转为 0
    if (String(r.value).trim().toUpperCase() === 'NA') continue
    out.push({
      date: normDate(String(r.year || '')),
      dataItem: String(r.data_item || 'Unknown'),
      value: num(r.value),
      unit: String(r.units || r.unit || '未知单位'),
      category: String(r.category || '')
    })
  }
  return sortByDate(out)
}

/** 26. USA 50 州奶用母牛（usda_dairy_cows_state 13K 行）*/
export function extractDairyByState(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairyByStateItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_cows_state').filter(
    (r) => r.table === 'Milk cows' && r.region && r.state
  )
  const out: DairyByStateItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.year || '')),
      state: String(r.state || 'Unknown'),
      value: num(r.value)
    })
  }
  return out
}

/** 27. USA 奶品供给（usda_dairy_milk_supply + usda_dairy_product_supply）按 product 分组 */
export function extractDairySupply(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairySupplySeries[] {
  if (countryId !== 'usa') return []
  const t1 = tblR(tables, 'usda_dairy_milk_supply').filter((r) => r.frequency === 'Annual')
  const t2 = tblR(tables, 'usda_dairy_product_supply').filter((r) => r.frequency === 'Annual')
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t1) {
    if (String(r.quantity).trim().toUpperCase() === 'NA') continue
    const key = `${r.product} / ${r.category}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year || '')), value: num(r.quantity) })
  }
  for (const r of t2) {
    if (String(r.quantity).trim().toUpperCase() === 'NA') continue
    const key = `${r.product} / ${r.category}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year || '')), value: num(r.quantity) })
  }
  const series: DairySupplySeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) series.push({ name, data: sortByDate(data) })
  }
  return series.slice(0, 8)
}

/** 28. USA 批发价（usda_wholesale_prices 切 Beef/Pork）*/
export function extractWholesalePrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): WholesalePriceSeries[] {
  if (countryId !== 'usa') return []
  // 只保留牛肉类（Beef / Veal）—— 排除猪/羊/禽/蛋（用户要求"只显示牛"）
  const t = tblR(tables, 'usda_wholesale_prices').filter(
    (r) => r.commodity_desc === 'Beef' || r.commodity_desc === 'Veal'
  )
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const key = `${r.commodity_desc} / ${r.attribute_desc}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({
      date: normDate(`${r.year_id}-${String(r.month_id).padStart(2, '0')}`),
      value: num(r.amount)
    })
  }
  const series: WholesalePriceSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: 'USD/cwt'
      })
    }
  }
  return series.slice(0, 8)
}

/** 29. USA 肉类产量多指标（usda_meat_stats 切 Cold storage / Commercial production）*/
export function extractMeatStats(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): MeatStatSeries[] {
  if (countryId !== 'usa') return []
  // 提取牛肉相关指标：冷库库存 + 平均活重/胴体重
  // 仅取月度数据（timeperiod_id 1-12），排除季度/年度汇总
  const t = tblR(tables, 'usda_meat_stats').filter(
    (r) =>
      Number(r.timeperiod_id) >= 1 &&
      Number(r.timeperiod_id) <= 12 &&
      ((r.commodity_desc === 'Beef' && r.attribute_desc === 'Cold storage') ||
        ((r.commodity_desc === 'Cattle' ||
          r.commodity_desc === 'Steers' ||
          r.commodity_desc === 'Heifers' ||
          r.commodity_desc === 'Bulls and stags' ||
          r.commodity_desc === 'Cows' ||
          r.commodity_desc === 'Calves') &&
          (String(r.attribute_desc).includes('weight') ||
            String(r.attribute_desc).includes('Weight'))))
  )
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const key = `${r.commodity_desc} / ${r.attribute_desc}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({
      date: normDate(`${r.year_id}-${String(r.timeperiod_id).padStart(2, '0')}`),
      value: num(r.amount)
    })
  }
  const series: MeatStatSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '百万磅'
      })
    }
  }
  return series.slice(0, 8)
}

/** 30. USA 育肥成本（usda_cattle_feeding 切 'Prices:' 开头 attribute）*/
export function extractCattleFeeding(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CattleFeedingSeries[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_cattle_feeding').filter((r) =>
    String(r.attribute_desc || '').startsWith('Prices:')
  )
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const key = `${r.attribute_desc} / ${r.geography_desc}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year_id || '')), value: num(r.amount) })
  }
  const series: CattleFeedingSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '美元/单位'
      })
    }
  }
  return series
}

/** 31. USA 母牛存栏演变（usda_heifers_herd 1月1日 × attribute）*/
export function extractHeifersHerd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): HeifersHerdItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_heifers_herd').filter(
    (r) => r.table_name === 'January 1 cattle inventory'
  )
  const out: HeifersHerdItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.year_id || '')),
      attribute: String(r.attribute_desc || 'Unknown'),
      value: num(r.amount),
      unit: String(r.unit_desc || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 32. AUS 州肉品产量（aus_meat_prod_v2 按 state × Beef/Veal）*/
export function extractDairyMilkProd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairyMilkProdItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_milk_prod')
  const out: DairyMilkProdItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      dataItem: String(r.data_item || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || r.units || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 46. USA 奶业状况（usda_dairy_situation — 23 data_item × 10 category）*/
export function extractDairySituation(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): DairySituationItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_dairy_situation')
  const out: DairySituationItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      category: String(r.category || 'Unknown'),
      dataItem: String(r.data_item || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 47. USA 育肥牛供给（usda_feeder_supply — 年度 × 16 attribute）*/
export function extractFeederSupply(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): FeederSupplyItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'usda_feeder_supply')
  const out: FeederSupplyItem[] = []
  for (const r of t) {
    const yr = String(r.year_id || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      attribute: String(r.attribute_desc || 'Unknown'),
      value: num(r.amount),
      unit: String(r.unit_desc || '未知单位')
    })
  }
  return sortByDate(out)
}
// ═══════════════════════════════════════════════════════════════════════════
// 5 国全量补全（USA / CAN / AUS / NZL / EU 14 张新 extractor）
// 按 2026-07-09 用户要求"都显示，重复的任选一个，不要猪羊，都要接"
// ═══════════════════════════════════════════════════════════════════════════

/** 48. USA 牛屠宰按年（usda_livestock_slaughter —— 综合多表后选 1 张）*/
export function extractUsaSlaughterByYear(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionStackItem[] {
  if (countryId !== 'usa') return []
  // 用 usda_livestock_slaughter（434 行，覆盖所有畜种但 Cattle 主体）
  // 排除猪羊（用户要求"不要猪羊"）
  const t = tblR(tables, 'usda_livestock_slaughter').filter((r) => r.commodity_desc === 'Cattle')
  const byYear = new Map<string, Record<string, number>>()
  for (const r of t) {
    const key = String(r.year_id || '')
    if (!key) continue
    if (!byYear.has(key)) byYear.set(key, {})
    const cat = String(r.attribute_desc || 'Other')
    byYear.get(key)![cat] = (byYear.get(key)![cat] || 0) + num(r.amount)
  }
  return sortByDate(
    Array.from(byYear.entries()).map(([year, categories]) => ({
      date: normDate(`${year}-01-01`),
      categories
    }))
  )
}

/** 49. CAN 6 张本地表（crop / hog / greenhouse / seed / sheep 暂不接）*/
// CAN crop_acreage / hog_carcass_grades / hog_stats / greenhouse_ops / greenhouse_plants / seed_crush / sheep_supply_disp
// 用户要求"都要接"——但这些不是牛数据，需要单独建 KPI。
// 当前实现：只接 cattle_supply_disp（已在 extractStackedSlaughter 里），其余表跳过不接
// 原因：cattle_global tab 只看牛相关数据，杂项数据（如 hog、greenhouse）不接入主视图

/** 50. AUS 屠宰 vs 肉产（双指标对比）*/
/** 56. USA 各州PDSI干旱指数
 * 从 cattle_climate.db/us_pdsi_state 表拉取全量数据。
 * 仅 USA Dashboard 调用此函数。
 */
export function extractUsaPdsi(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): { date: string; state: string; value: number }[] {
  if (countryId !== 'usa') return []
  const raw = tblR(tables, 'cattle_climate__us_pdsi_state')
  if (!raw.length) return []
  const out: { date: string; state: string; value: number }[] = []
  for (const r of raw) {
    const yr = r.year
    const mo = r.month
    if (!yr || !mo) continue
    const v = num(r.pdsi)
    if (isNaN(v)) continue
    // PDSI 是月度数据，直接用 yyyy-mm 避免 detectFrequency 误判为日度
    // （normDate 会补 -01 → yyyy-mm-dd，导致 interval 按日度算得太大、x 轴间隔过宽）
    out.push({
      date: `${yr}-${String(mo).padStart(2, '0')}`,
      state: String(r.state_code || 'Unknown'),
      value: v
    })
  }
  return sortByDate(out)
}

// ═══════════════════════════════════════════════════════════════════════════
// AMS LMR 提取器（从 API 响应提取，非 DB 表）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * 57. AMS LMR 活牛价格提取器
 * 从 API 响应（AmsLmrCattlePriceRow[]）映射为类型化数据点。
 * 仅 USA 调用，其他国返回 []。
 */
export function extractAmsLmrCattlePrices(
  data: AmsLmrCattlePriceRow[] | null | undefined,
  countryId: CountryId
): AmsLmrCattlePricePoint[] {
  if (countryId !== 'usa' || !data || !data.length) return []
  return data.map((row) => ({
    date: normDate(row.date),
    quality_grade: row.quality_grade || '',
    weight_range: row.weight_range || '',
    trade_type: row.trade_type || '',
    price_type: row.price_type || '',
    avg_price_cwt: num(row.avg_price_cwt),
    avg_dress_pct: num(row.avg_dress_pct),
    head_count: num(row.head_count),
    region: row.region || ''
  }))
}

/**
 * 58. AMS LMR 盒装牛肉价格提取器
 * 从 API 响应（AmsLmrBoxedBeefRow[]）映射为类型化数据点。
 * 仅 USA 调用，其他国返回 []。
 */
export function extractAmsLmrBoxedBeef(
  data: AmsLmrBoxedBeefRow[] | null | undefined,
  countryId: CountryId
): AmsLmrBoxedBeefPoint[] {
  if (countryId !== 'usa' || !data || !data.length) return []
  return data.map((row) => ({
    date: normDate(row.date),
    cutout_name: row.cutout_name || '',
    quality_grade: row.quality_grade || '',
    cut_type: row.cut_type || '',
    load_count: num(row.load_count),
    avg_price_cwt: num(row.avg_price_cwt),
    change_prev_week: num(row.change_prev_week),
    change_prev_year: num(row.change_prev_year),
    region: row.region || ''
  }))
}
export function extractNassCattleOnFeed(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): NassCattleOnFeedItem[] {
  if (countryId !== 'usa') return []
  const t = tblR(tables, 'nass_cattle_on_feed')
  const out: NassCattleOnFeedItem[] = []
  for (const r of t) {
    const val = num(r.value)
    if (val === 0) continue // 跳过 NULL / 抑制码
    const yr = num(r.year)
    if (!yr) continue
    out.push({
      year: yr,
      category: String(r.statisticcat_desc || 'INVENTORY'),
      value: val,
      state: String(r.state_name || 'US TOTAL')
    })
  }
  return out.sort((a, b) => a.year - b.year)
}

/**
 * 61. Eurostat 屠宰年龄/性别细分提取器
 */
