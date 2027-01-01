/**
 * Australia Dashboard — 数据加载与转换逻辑
 *
 * 从 AustraliaDashboard 的数据层，处理 MLA 7 张表：
 *   - mla_report5_indicators_by_indicator — 活牛现货价格指标（19 个指标，日度）
 *   - mla_report6_indicators_by_saleyard — 拍卖场×指标价格（采样 Top 5）
 *   - mla_report1_exports — 出口目的国明细
 *   - mla_report4_yardings — 拍卖场交易量
 *   - mla_report3_slaughter_prod — 屠宰与产量
 *   - mla_report7_global_cattle — 全球牛价对比
 *   - mla_report10_nlrs_slaughter — NLRS 屠宰
 *
 * MLA 表通过 fetchCountryTables('australia') 自动加载，key 格式为 `mla__{table}`。
 * 大表 mla_report6 通过 sampleAustraliaMlaSaleyard 采样接口获取。
 */

import type { PricePoint, PriceSeries, ProductionStackItem } from '@/types/cattle-global'
import { fetchCountryTables } from './fetcher'
import { sampleAustraliaMlaSaleyard } from '@/api/market/cattle-global'

// ── 类型 ──

/** MLA 表原始行（宽表，字段随表结构变化） */
export interface MlaTableRow {
  [column: string]: string | number | null | undefined
  // 通用时间字段
  date?: string
  calendar_date?: string
  report_date?: string
  result_date?: string
  indicator_date?: string
  // Report 1: 出口
  country_desc?: string
  meat_type_group_desc?: string
  weight_amt?: number
  // Report 3: 屠宰产量
  report_type?: string
  category?: string
  location_id?: string
  unit_of_measure?: string
  value_amt?: number
  // Report 4: 拍卖场
  category_desc?: string
  state_id?: string
  saleyard_id?: string
  head_count?: number
  // Report 5: 活牛指标
  indicator_desc?: string
  indicator?: string
  indicator_value?: number
  // Report 7: 全球牛价
  indicator_units?: string
  country_code?: string
  species_id?: string
  currency_code?: string
  // Report 8/9: US 市场/进口
  indicator_name?: string
  // Report 10: NLRS 屠宰
  contributor_state_id?: string
  slaughter_count?: number
}

export interface AustraliaDashboardData {
  /** 活牛价格指标，按 indicator_desc 分组的 PricePoint[] */
  liveCattleIndicators: Record<string, PricePoint[]>
  /** 拍卖场×指标价格，key 格式: `{saleyard_id}_{indicator_desc}` */
  saleyardPrices: Record<string, PricePoint[]>
  /** 出口流向数据（原始行数组） */
  exportsByCountry: AustraliaExportRow[]
  /** 拍卖场交易量数据（原始行数组） */
  yardings: AustraliaYardingRow[]
  /** 屠宰与产量堆叠数据（report3） */
  slaughterProd: {
    slaughter: ProductionStackItem[]
    production: ProductionStackItem[]
  }
  /** 全球牛价对比（report7） */
  globalCattle: {
    series: PriceSeries[]
    indicator: string
    unit: string
  }
  /** NLRS 屠宰堆叠数据（report10） */
  nlrsSlaughter: ProductionStackItem[]
  /** MLA US 进口流向数据（report9, 按 indicator_name 分组的 PriceSeries） */
  usImportSeries: PriceSeries[]
  /** MLA US 国内市场数据（report8, 按 indicator_name 分组的 PriceSeries） */
  usDomesticSeries: PriceSeries[]
}

/** 出口流向行 */
export interface AustraliaExportRow {
  date: string
  country: string
  meatType: string
  weightAmt: number
}

/** 拍卖场交易量行 */
export interface AustraliaYardingRow {
  date: string
  category: string
  state: string
  saleyard: string
  headCount: number
}

// ── 工具函数 ──

/** 客户端日期过滤：保留 dateField 值在 [dateStart, dateEnd] 范围内的行 */
const filterByDate = (
  rows: MlaTableRow[],
  dateStart?: string | null,
  dateEnd?: string | null,
  dateField = 'calendar_date'
): MlaTableRow[] => {
  if (!dateStart && !dateEnd) return rows
  return rows.filter((row) => {
    const d = String(row[dateField] || row.date || '')
    if (!d) return false
    if (dateStart && d < dateStart) return false
    if (dateEnd && d > dateEnd) return false
    return true
  })
}

// ── Report 3: 屠宰与产量 extractor ──

/**
 * 从 mla_report3_slaughter_prod 提取屠宰与产量数据
 *
 * 字段: report_date, report_type, category, location_id, unit_of_measure, value_amt
 * - report_type 区分 "屠宰" vs "产量"
 * - category 是牛种类别（如 Cattle, Calves 等）
 * - location_id 是州
 */
function extractMlaSlaughterProd(raw: MlaTableRow[]): {
  slaughter: ProductionStackItem[]
  production: ProductionStackItem[]
} {
  // 按 (report_type, report_date) 聚合 → { category → value }
  const slaughterMap = new Map<string, Record<string, number>>()
  const productionMap = new Map<string, Record<string, number>>()

  // 屠宰口径：3 类互斥 —— 剔除汇总类 'Cattle (Excl. Calves)'（= Bulls+Steers + Cows+Heifers，会 double-count）
  const SLAUGHTER_CATEGORIES = new Set([
    'Calves',
    'Bulls, Bullocks And Steers',
    'Bulls, bullocks and steers',
    'Cows And Heifers',
    'Cows and heifers'
  ])
  // 产量口径：大牛(不含犊牛) + 犊牛，二者互斥
  const PRODUCTION_CATEGORIES = new Set([
    'Cattle',
    'Calves',
    'Cattle (Excl. Calves)',
    'Cattle (excl. calves)'
  ])

  for (const row of raw) {
    const date = String(row.report_date || row.date || '').slice(0, 10)
    if (!date) continue

    // report_type 兼容中英文（库里实际存 'Slaughter' / 'Production'）
    const reportType = String(row.report_type || '')
      .trim()
      .toLowerCase()
    const isSlaughter = reportType === 'slaughter' || reportType === '屠宰'
    const isProduction = reportType === 'production' || reportType === '产量'
    if (!isSlaughter && !isProduction) continue

    const category = String(row.category || 'Other').trim()
    const locationId = String(row.location_id || '').trim()

    // 排除 Australia 合计行（避免与各州数据重复堆叠）
    if (locationId === 'Australia') continue

    // 只保留对应口径的牛类（排除 Sheep/Pigs/Lambs/Chickens/Total Red Meat）
    const allowedCategories = isSlaughter ? SLAUGHTER_CATEGORIES : PRODUCTION_CATEGORIES
    if (!allowedCategories.has(category)) continue

    const rawValue = Number(row.value_amt)
    if (isNaN(rawValue)) continue
    // 统一单位口径：屠宰量源单位 = 000（千头）→ 转为「头」；产量源单位 = Tonnes（吨）保持不变
    const value = isSlaughter ? rawValue * 1000 : rawValue

    const targetMap = isSlaughter ? slaughterMap : productionMap

    if (!targetMap.has(date)) {
      targetMap.set(date, {})
    }
    const entry = targetMap.get(date)!
    entry[category] = (entry[category] || 0) + value
  }

  const mapToItems = (m: Map<string, Record<string, number>>): ProductionStackItem[] => {
    const items: ProductionStackItem[] = []
    for (const [date, categories] of m) {
      items.push({ date, categories })
    }
    items.sort((a, b) => a.date.localeCompare(b.date))
    return items
  }

  return {
    slaughter: mapToItems(slaughterMap),
    production: mapToItems(productionMap)
  }
}

// ── Report 7: 全球牛价对比 extractor ──

/**
 * 从 mla_report7_global_cattle 提取全球牛价对比数据
 *
 * 字段: indicator_date, species_id, country_code, indicator_desc,
 *       indicator_units, indicator_value, currency_code
 */
function extractMlaGlobalCattle(raw: MlaTableRow[]): {
  series: PriceSeries[]
  indicator: string
  unit: string
} {
  // 按 (country_code, indicator_desc) 分组聚合
  const byCountryAndIndicator = new Map<string, Map<string, PricePoint[]>>()
  const indicatorSet = new Set<string>()

  for (const row of raw) {
    const date = String(row.indicator_date || row.date || '').slice(0, 10)
    if (!date) continue

    const countryCode = String(row.country_code || '').trim()
    const indicatorDesc = String(row.indicator_desc || '').trim()
    const value = Number(row.indicator_value)

    if (!countryCode || !indicatorDesc || isNaN(value)) continue
    indicatorSet.add(indicatorDesc)

    if (!byCountryAndIndicator.has(countryCode)) {
      byCountryAndIndicator.set(countryCode, new Map())
    }
    const indMap = byCountryAndIndicator.get(countryCode)!
    if (!indMap.has(indicatorDesc)) {
      indMap.set(indicatorDesc, [])
    }
    indMap.get(indicatorDesc)!.push({ date, value })
  }

  // 选择第一个 indicator_desc 作为默认
  const indicator = indicatorSet.size > 0 ? [...indicatorSet][0] : ''
  // 提取单位
  let unit = ''
  for (const row of raw) {
    if (String(row.indicator_desc || '').trim() === indicator) {
      unit = String(row.indicator_units || '')
      break
    }
  }

  // 按 indicator 过滤后构建 series
  const series: PriceSeries[] = []
  for (const [countryCode, indMap] of byCountryAndIndicator) {
    const points = indMap.get(indicator)
    if (!points || !points.length) continue
    // 去重（同一日期可能有多条）
    const deduped = new Map<string, number>()
    for (const p of points) {
      deduped.set(p.date, p.value)
    }
    const data: PricePoint[] = []
    for (const [d, v] of deduped) {
      data.push({ date: d, value: v })
    }
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name: countryCode,
      data,
      unit,
      frequency: '月度',
      source: 'MLA'
    })
  }

  return { series, indicator, unit }
}

// ── Report 10: NLRS 屠宰 extractor ──

/**
 * 从 mla_report10_nlrs_slaughter 提取 NLRS 屠宰数据
 *
 * 字段: result_date, contributor_state_id, species_id, slaughter_count
 */
function extractMlaNlrsSlaughter(raw: MlaTableRow[]): ProductionStackItem[] {
  // 按 (result_date, contributor_state_id) 聚合 → { species_id → slaughter_count }
  const byDateState = new Map<string, Map<string, Record<string, number>>>()

  for (const row of raw) {
    const date = String(row.result_date || row.date || '').slice(0, 10)
    if (!date) continue

    const state = String(row.contributor_state_id || '').trim()
    const species = String(row.species_id || 'Other').trim()

    // 只保留牛产品（Cattle + Calves）
    const CATTLE_SPECIES = new Set(['Cattle', 'Calves', 'Bovine', 'BOV'])
    if (!CATTLE_SPECIES.has(species)) continue

    const count = Number(row.slaughter_count)
    if (!state || isNaN(count)) continue

    if (!byDateState.has(date)) {
      byDateState.set(date, new Map())
    }
    const stateMap = byDateState.get(date)!
    if (!stateMap.has(state)) {
      stateMap.set(state, {})
    }
    stateMap.get(state)![species] = (stateMap.get(state)![species] || 0) + count
  }

  // 平铺为 ProductionStackItem：date + categories = { "NSW_Bovine": 123, "QLD_Bovine": 456, ... }
  const items: ProductionStackItem[] = []
  for (const [date, stateMap] of byDateState) {
    const categories: Record<string, number> = {}
    for (const [state, speciesMap] of stateMap) {
      for (const [species, count] of Object.entries(speciesMap)) {
        categories[`${state}_${species}`] = count
      }
    }
    items.push({ date, categories })
  }
  items.sort((a, b) => a.date.localeCompare(b.date))
  return items
}

// ── Report 9: US Import extractor ──

/**
 * 从 mla_report9_us_import 提取 US 进口流向价格数据
 *
 * 字段: indicator_name, indicator_date, indicator_units, indicator_value
 * 按 indicator_name 分组，每个 indicator 一条 PriceSeries 折线
 */
function extractMlaUsImport(raw: MlaTableRow[]): PriceSeries[] {
  if (!raw || !raw.length) return []

  // 按 indicator_name 分组
  const byIndicator = new Map<string, PricePoint[]>()
  for (const row of raw) {
    const name = String(row.indicator_name || '').trim()
    const date = String(row.indicator_date || '').trim()
    const value = Number(row.indicator_value)
    const _unit = String(row.indicator_units || 'US c/lb')

    if (!name || !date || isNaN(value)) continue

    if (!byIndicator.has(name)) {
      byIndicator.set(name, [])
    }
    byIndicator.get(name)!.push({ date, value })
  }

  const series: PriceSeries[] = []
  for (const [name, points] of byIndicator) {
    // 去重排序
    const deduped = new Map<string, number>()
    for (const p of points) {
      deduped.set(p.date, p.value)
    }
    const data: PricePoint[] = []
    for (const [d, v] of deduped) {
      data.push({ date: d, value: v })
    }
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name,
      data,
      unit: 'US c/lb',
      frequency: '周度',
      source: 'MLA'
    })
  }

  return series
}

// ── Report 8: US Domestic extractor ──

/**
 * 从 mla_report8_us_domestic 提取 US 国内市场数据
 *
 * 字段: indicator_name, indicator_date, indicator_units, indicator_value
 * 按 indicator_name 分组
 */
function extractMlaUsDomestic(raw: MlaTableRow[]): PriceSeries[] {
  if (!raw || !raw.length) return []

  const byIndicator = new Map<string, PricePoint[]>()
  for (const row of raw) {
    const name = String(row.indicator_name || '').trim()
    const date = String(row.indicator_date || '').trim()
    const value = Number(row.indicator_value)

    if (!name || !date || isNaN(value)) continue

    if (!byIndicator.has(name)) {
      byIndicator.set(name, [])
    }
    byIndicator.get(name)!.push({ date, value })
  }

  const series: PriceSeries[] = []
  for (const [name, points] of byIndicator) {
    const deduped = new Map<string, number>()
    for (const p of points) {
      deduped.set(p.date, p.value)
    }
    const data: PricePoint[] = []
    for (const [d, v] of deduped) {
      data.push({ date: d, value: v })
    }
    data.sort((a, b) => a.date.localeCompare(b.date))
    series.push({
      name,
      data,
      unit: 'US c/lb',
      frequency: '周度',
      source: 'MLA'
    })
  }

  return series
}

// ── 主加载函数 ──

export async function loadAustraliaDashboardData(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<AustraliaDashboardData> {
  // 1. 调用 fetchCountryTables('australia')，传 dateRange 给后端 SQL 过滤
  //    这会自动加载 cattle_australia.db（含 mla__ 前缀的 MLA 表，已并入同库）
  const dateRange = dateStart && dateEnd ? { start: dateStart, end: dateEnd } : undefined
  const result = await fetchCountryTables('australia', dateRange)
  const data: Record<string, MlaTableRow[]> = result.data || {}

  // 2. 从 result 中取 MLA 表数据
  //    key 格式: mla__mla_report1_exports, mla__mla_report4_yardings, mla__mla_report5_indicators_by_indicator
  let report1Raw: MlaTableRow[] = data['mla__mla_report1_exports'] || []
  let report4Raw: MlaTableRow[] = data['mla__mla_report4_yardings'] || []
  let report5Raw: MlaTableRow[] = data['mla__mla_report5_indicators_by_indicator'] || []

  // 对 report1/report4/report5 应用日期过滤
  report1Raw = filterByDate(report1Raw, dateStart, dateEnd, 'result_date')
  report4Raw = filterByDate(report4Raw, dateStart, dateEnd, 'report_date')
  report5Raw = filterByDate(report5Raw, dateStart, dateEnd, 'calendar_date')

  // 3. 处理 mla_report5: 按 indicator 分组 → PricePoint[]
  const liveCattleIndicators: Record<string, PricePoint[]> = {}
  for (const row of report5Raw) {
    const indicator: string | undefined = row.indicator_desc || row.indicator
    if (!indicator) continue

    // 只保留牛类指标（排除 Lamb/Mutton/Sheep）
    const NON_CATTLE_INDICATORS = new Set([
      'National Trade Lamb Indicator',
      'National Restocker Lamb Indicator',
      'National Mutton Indicator',
      'National Light Lamb Indicator',
      'National Heavy Lamb Indicator',
      'National Merino Lamb Indicator',
      'Online Lamb Indicator',
      'Online Sheep Indicator'
    ])
    if (NON_CATTLE_INDICATORS.has(indicator)) continue

    const dateStr: string = String(row.calendar_date || row.date || '')
    const val = Number(row.indicator_value)
    if (!dateStr || isNaN(val)) continue
    if (!liveCattleIndicators[indicator]) {
      liveCattleIndicators[indicator] = []
    }
    liveCattleIndicators[indicator].push({
      date: dateStr,
      value: val
    })
  }
  // 排序每个 indicator 的序列
  for (const key of Object.keys(liveCattleIndicators)) {
    liveCattleIndicators[key].sort((a, b) => a.date.localeCompare(b.date))
  }

  // 4. 调用 sampleAustraliaMlaSaleyard 获取 Top 5 拍卖场数据
  const saleyardPrices: Record<string, PricePoint[]> = {}
  try {
    const saleyardData = await sampleAustraliaMlaSaleyard({ topN: 500, indicator: 'EYCI' })
    const rows: MlaTableRow[] = saleyardData.data || saleyardData || []
    for (const row of rows) {
      const saleyardId: string = String(row.saleyard_id || '')
      const indicatorDesc: string = String(row.indicator_desc || '')
      if (!saleyardId || !indicatorDesc) continue
      const dateStr: string = String(row.calendar_date || row.date || '')
      const val = Number(row.indicator_value)
      if (!dateStr || isNaN(val)) continue
      const key = `${saleyardId}_${indicatorDesc}`
      if (!saleyardPrices[key]) {
        saleyardPrices[key] = []
      }
      saleyardPrices[key].push({
        date: dateStr,
        value: val
      })
    }
    for (const key of Object.keys(saleyardPrices)) {
      saleyardPrices[key].sort((a, b) => a.date.localeCompare(b.date))
    }
  } catch {
    // 采样 API 可能不可用，静默失败
  }

  // 5. 处理 mla_report1_exports: 出口流向
  const exportsByCountry: AustraliaExportRow[] = report1Raw.map((row: MlaTableRow) => ({
    date: String(row.result_date || row.date || ''),
    country: String(row.country_desc || ''),
    meatType: String(row.meat_type_group_desc || ''),
    weightAmt: Number(row.weight_amt || 0)
  }))

  // 6. 处理 mla_report4_yardings: 拍卖场交易量
  const yardings: AustraliaYardingRow[] = report4Raw.map((row: MlaTableRow) => ({
    date: String(row.report_date || row.date || ''),
    category: String(row.category_desc || ''),
    state: String(row.state_id || ''),
    saleyard: String(row.saleyard_id || ''),
    headCount: Number(row.head_count || 0)
  }))

  // 7. 处理 mla_report3_slaughter_prod: 屠宰与产量
  let report3Raw: MlaTableRow[] = data['mla__mla_report3_slaughter_prod'] || []
  report3Raw = filterByDate(report3Raw, dateStart, dateEnd, 'report_date')
  const slaughterProd = extractMlaSlaughterProd(report3Raw)

  // 8. 处理 mla_report7_global_cattle: 全球牛价对比
  let report7Raw: MlaTableRow[] = data['mla__mla_report7_global_cattle'] || []
  report7Raw = filterByDate(report7Raw, dateStart, dateEnd, 'indicator_date')
  const globalCattle = extractMlaGlobalCattle(report7Raw)

  // 9. 处理 mla_report10_nlrs_slaughter: NLRS 屠宰
  let report10Raw: MlaTableRow[] = data['mla__mla_report10_nlrs_slaughter'] || []
  report10Raw = filterByDate(report10Raw, dateStart, dateEnd, 'result_date')
  const nlrsSlaughter = extractMlaNlrsSlaughter(report10Raw)

  // 10. 处理 mla_report9_us_import: US 进口流向价格
  let report9Raw: MlaTableRow[] = data['mla__mla_report9_us_import'] || []
  report9Raw = filterByDate(report9Raw, dateStart, dateEnd, 'indicator_date')
  const usImportSeries = extractMlaUsImport(report9Raw)

  // 11. 处理 mla_report8_us_domestic: US 国内市场
  let report8Raw: MlaTableRow[] = data['mla__mla_report8_us_domestic'] || []
  report8Raw = filterByDate(report8Raw, dateStart, dateEnd, 'indicator_date')
  const usDomesticSeries = extractMlaUsDomestic(report8Raw)

  return {
    liveCattleIndicators,
    saleyardPrices,
    exportsByCountry,
    yardings,
    slaughterProd,
    globalCattle,
    nlrsSlaughter,
    usImportSeries,
    usDomesticSeries
  }
}
