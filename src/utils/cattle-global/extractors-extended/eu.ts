/**
 * 欧盟 extractor（肉品产量 / 牛奶 / 肉品平衡 / Comext 贸易 / 牛肉贸易 / 屠宰按龄 / 价格指数 / 乳脂蛋白 / 奶价 / 作物价）
 *
 * 从 extractors-extended.ts（1941 行单体）按国别/主题拆分而来，对外 API 不变：
 * 原文件已退化为 barrel，下游 import 无需改动。
 */

import type {
  CountryId,
  EuroMeatBalanceResult,
  EuroMeatProdItem,
  EuroMilkItem,
  PriceSeries
} from '@/types/cattle-global'
import type {
  ComextFoodTradeItem,
  EuroBeefTradeItem,
  PriceIndexItem,
  SlaughterByAgeItem
} from '@/types/cattle-global/country'
import { normDate, num, sortByDate, tblR, type RawRow } from '../helpers'

export function extractEuroMeatProd(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMeatProdItem[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_meat_prod').filter(
    (r) => r.meat_zh === '牛肉总计' || r.meat_zh === '牛肉'
  )
  const out: EuroMeatProdItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    // r.period 已是 "YYYY-MM" 格式，直接传 normDate
    out.push({
      date: normDate(String(r.period || '')),
      meat: String(r.meat_zh || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || '未知单位')
    })
  }
  return sortByDate(out)
}

/** 36. EU 牛奶多指标（euro_milk 按 dairyprod_zh × year）*/
export function extractEuroMilk(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMilkItem[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_milk')
  const out: EuroMilkItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    out.push({
      date: normDate(String(yr)),
      product: String(r.dairyprod_zh || 'Unknown'),
      value: num(r.value),
      unit: String(r.unit || '未知单位')
    })
  }
  return sortByDate(out)
}

/**
 * EU 牛肉屠宰量（euro_meat_balance 孤儿表 → 现接入 EU Tab）。
 * 该表名义为"肉类平衡表"，实测仅含 SLAUGHT（屠宰）分量（无消费/进口/出口），
 * 故此处只取 B1000（牛肉）× SLAUGHT，按成员国/年展示：EU27 总量趋势 + 各成员国排名。
 */
export function extractEuroMeatBalance(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMeatBalanceResult {
  const empty: EuroMeatBalanceResult = {
    has: false,
    latestYear: null,
    eu27Trend: [],
    eu27TrendTonne: [],
    topStates: []
  }
  if (countryId !== 'europe') return empty
  const t = tblR(tables, 'euro_meat_balance').filter(
    (r) => r.meat_item_es === 'B1000' && r.balance_item_es === 'SLAUGHT'
  )
  if (!t.length) return empty
  const latestYear = Math.max(...t.map((r) => num(r.year)))
  const eu27Trend = t
    .filter((r) => r.geo_es === 'EU27_2020' && r.unit === 'THS_HD')
    .map((r) => ({ date: String(num(r.year)), value: num(r.value) }))
    .sort((a, b) => a.date.localeCompare(b.date))
  const eu27TrendTonne = t
    .filter((r) => r.geo_es === 'EU27_2020' && r.unit === 'THS_T')
    .map((r) => ({ date: String(num(r.year)), value: num(r.value) }))
    .sort((a, b) => a.date.localeCompare(b.date))
  const topStates = t
    .filter((r) => r.geo_es !== 'EU27_2020' && num(r.year) === latestYear && r.unit === 'THS_HD')
    .map((r) => ({ geo: String(r.geo_es), value: num(r.value) }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 15)
  return { has: true, latestYear, eu27Trend, eu27TrendTonne, topStates }
}

// ═══════════════════════════════════════════════════════════════════════════
// EU Tab 补全：后端有但前端没做图（3 个新 extractor）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * 59. Eurostat Comext 食品大类贸易提取器（SITC 食品/饮料/烟草，非 HS6 牛肉）
 */
export function extractComextFoodTrade(
  countryId: string,
  allTables: Record<string, unknown[]>
): ComextFoodTradeItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['comext_beef_trade'] as RawRow[]
  if (!table?.length) return []

  const hs6NameMap: Record<string, string> = {
    // COMEXT 产品章节标签（comext_beef_trade.product 实际存储值，非 HS6 编码）
    'Food, drinks and tobacco': '食品、饮料与烟草',
    '020110': '鲜或冷藏整头及半头牛肉',
    '020120': '鲜或冷藏带骨牛肉',
    '020130': '鲜或冷藏去骨牛肉',
    '020210': '冻整头及半头牛肉',
    '020220': '冻带骨牛肉',
    '020230': '冻去骨牛肉',
    '020610': '鲜或冷藏牛杂碎',
    '020621': '冻牛舌',
    '020622': '冻牛肝',
    '020629': '其他冻牛杂碎',
    '160250': '制作或保藏的牛肉及牛杂碎',
    '160210': '均化制作或保藏的肉',
    '160220': '制作或保藏的动物肝',
    '160290': '其他制作或保藏的肉及杂碎',
    '160232': '制作或保藏的鸡肉',
    '160249': '其他制作或保藏的猪肉'
  }

  return table
    .filter((r) => r.value !== null)
    .map((r) => ({
      product: String(r.product),
      productName: hs6NameMap[String(r.product)] || String(r.product),
      flow: String(r.flow) === '1' ? 'import' : 'export',
      time: String(r.time),
      value: Number(r.value),
      unit: r.unit === 'VALUE_IN_EUROS' ? 'EUR' : 'KG'
    }))
}

/**
 * 59b. Eurostat COMEXT 真实牛肉贸易提取器（DS-045409 CN8，独立单源）
 *
 * 数据表：euro_beef_trade（与 comext_beef_trade 食品表物理隔离，绝不混源）。
 * 仅 europe 有值。
 */
const BEEF_CN8_NAMES: Record<string, string> = {
  '0201': '鲜或冷藏牛肉及食用杂碎',
  '0202': '冷冻牛肉及食用杂碎',
  '0206': '鲜冷冻牛杂碎',
  '1502': '牛脂'
}

export function extractEuroBeefTrade(
  countryId: string,
  allTables: Record<string, unknown[]>
): EuroBeefTradeItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['euro_beef_trade'] as RawRow[]
  if (!table?.length) return []

  return table
    .filter((r) => r.value !== null)
    .map((r) => {
      const code = String(r.product || '')
      const prefix = code.slice(0, 4)
      return {
        product: code,
        productName: BEEF_CN8_NAMES[prefix] || code,
        flow: String(r.flow) === '1' ? 'import' : 'export',
        time: String(r.time),
        value: Number(r.value),
        unit: '百万 EUR'
      }
    })
}

/**
 * 60. NASS 育肥牛存栏（on feed）提取器
 *
 * 数据源：nass_cattle_on_feed 表（cattle_usa.db）
 * 维度：year × statisticcat_desc（INVENTORY / OPERATIONS）× state_name
 * 仅 USA 有值，其他国家返回 []。
 */
export function extractEuroSlaughterByAge(
  countryId: string,
  allTables: Record<string, unknown[]>
): SlaughterByAgeItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['euro_slaughter'] as RawRow[]
  if (!table?.length) return []

  return table
    .filter(
      (r) =>
        r.geo_es === 'EU27_2020' && r.value !== null && r.animals_zh && r.animals_zh !== '活牛总计'
    )
    .map((r) => ({
      date: String(r.year),
      category: String(r.animals_zh),
      head: Number(r.value)
    }))
}

/**
 * 61. Eurostat 价格指数提取器
 */
export function extractEuroPriceIndex(
  countryId: string,
  allTables: Record<string, unknown[]>
): PriceIndexItem[] {
  if (countryId !== 'europe') return []

  const table = allTables['euro_price_idx'] as RawRow[]
  if (!table?.length) return []

  return table
    .filter((r) => r.geo_es === 'EU27_2020' && r.value !== null)
    .map((r) => ({
      year: Number(r.year),
      month: Number(r.month),
      period: String(r.period || `${r.year}-${String(r.month).padStart(2, '0')}`),
      item: String(r.price_item_es),
      value: Number(r.value),
      unit: String(r.unit || 'Index')
    }))
}

// ═══════════════════════════════════════════════════════════════════════════
// 补全：EU 新增表 extractor（euro_fatprot / euro_milk_price / euro_crop_price）
// ═══════════════════════════════════════════════════════════════════════════

/** EU 主要成员国 ISO 代码 → 中文名称 */
const EU_COUNTRY_ZH: Record<string, string> = {
  DE: '德国',
  FR: '法国',
  IT: '意大利',
  ES: '西班牙',
  NL: '荷兰',
  PL: '波兰',
  IE: '爱尔兰',
  BE: '比利时',
  AT: '奥地利',
  DK: '丹麦',
  SE: '瑞典',
  FI: '芬兰',
  PT: '葡萄牙',
  CZ: '捷克',
  HU: '匈牙利',
  RO: '罗马尼亚',
  BG: '保加利亚',
  HR: '克罗地亚',
  SK: '斯洛伐克',
  SI: '斯洛文尼亚',
  LT: '立陶宛',
  LV: '拉脱维亚',
  EE: '爱沙尼亚',
  LU: '卢森堡',
  MT: '马耳他',
  CY: '塞浦路斯',
  EL: '希腊'
}

/** 乳脂肪/蛋白指标代码 → 中文 */
const MILKITEM_ZH: Record<string, string> = {
  FCA: '脂肪含量',
  PCA: '蛋白含量',
  FAT: '脂肪含量',
  PRO: '蛋白含量'
}

/**
 * 62. EU 乳脂肪/蛋白含量（euro_fatprot，EU27_2020 汇总）
 * 返回 EuroMilkItem[]，按 milkitem 分组为多线图。
 */
export function extractEuroFatprot(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): EuroMilkItem[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_fatprot').filter(
    (r) => r.geo_es === 'EU27_2020' && r.value !== null && r.value !== undefined
  )
  const out: EuroMilkItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    out.push({
      date: normDate(String(yr)),
      product: MILKITEM_ZH[String(r.milkitem_es)] || String(r.milkitem_es) || '未知',
      value: num(r.value),
      unit: '%'
    })
  }
  return sortByDate(out)
}

/**
 * 63. EU 原料奶收购价格（euro_milk_price，主要成员国多线）
 * 每个 2 字母国家代码为一条 PriceSeries，值为年度收购价格（EUR/吨）。
 */
export function extractEuroMilkPrice(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_milk_price')
  // 仅保留 2 字母国家代码（排除 NUTS 子区域如 AL01, AT11 等）
  const countryRows = t.filter((r) => {
    const geo = String(r.geo_es || '')
    return geo.length === 2 && EU_COUNTRY_ZH[geo] && r.value !== null && r.value !== undefined
  })

  // 按国家分组
  const byCountry = new Map<string, { date: string; value: number }[]>()
  for (const r of countryRows) {
    const geo = r.geo_es as string
    if (!byCountry.has(geo)) byCountry.set(geo, [])
    byCountry.get(geo)!.push({
      date: normDate(String(r.period || r.year || '')),
      value: num(r.value)
    })
  }

  const series: PriceSeries[] = []
  for (const [geo, data] of byCountry) {
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name: EU_COUNTRY_ZH[geo] || geo,
      data,
      unit: 'EUR/吨',
      frequency: '年度',
      source: 'Eurostat agr_r_milkpr'
    })
  }
  return series
}

/**
 * 64. EU 农作物价格指数（euro_crop_price，主要成员国多线）
 * 每个 2 字母国家代码为一条 PriceSeries，值为年度价格指数。
 */
export function extractEuroCropPrice(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  if (countryId !== 'europe') return []
  const t = tblR(tables, 'euro_crop_price')
  // 仅保留有中文名的 2 字母国家代码
  const countryRows = t.filter((r) => {
    const geo = String(r.geo_es || '')
    return geo.length === 2 && EU_COUNTRY_ZH[geo] && r.value !== null && r.value !== undefined
  })

  // 按国家分组
  const byCountry = new Map<string, { date: string; value: number }[]>()
  for (const r of countryRows) {
    const geo = r.geo_es as string
    if (!byCountry.has(geo)) byCountry.set(geo, [])
    byCountry.get(geo)!.push({
      date: normDate(String(r.period || r.year || '')),
      value: num(r.value)
    })
  }

  const series: PriceSeries[] = []
  for (const [geo, data] of byCountry) {
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name: EU_COUNTRY_ZH[geo] || geo,
      data,
      unit: '指数 (2015=100)',
      frequency: '年度',
      source: 'Eurostat apri_ap_crpouta'
    })
  }
  return series
}
