/**
 * Agridata 数据提取器
 * ===================
 * 将 Agridata EU 原始价格数据转换为图表所需的 PriceSeries 格式。
 *
 * 遵循现有 extractors-core.ts 的模式：
 *   - 输入：tables 字典（Record<string, any[]>）
 *   - 输出：PriceSeries[]（可直接传入 buildStackedLineChart / buildMultiLineChart）
 *
 * 三段映射（对应 PRD 要求）：
 *   - S1 饲料段：extractAgridataCereals() — 谷物价格堆积图
 *   - S2 养殖段：extractAgridataLivePrices() — 活牛价格堆积图
 *   - S3 屠宰段：extractAgridataCarcassPrices() — 胴体价格堆积图
 */

import type { PriceSeries } from '@/types/cattle-global'
import type {
  AgridataBeefPrice,
  AgridataCerealPrice,
  AgridataStackedSeries
} from '@/types/agridata-eu'

// ── EU 成员国代码 → 中文国名映射 ──

/** 27 个欧盟成员国的代码到中文国名映射表 */
const EU_MEMBER_STATE_NAMES: Record<string, string> = {
  AT: '奥地利',
  BE: '比利时',
  BG: '保加利亚',
  HR: '克罗地亚',
  CY: '塞浦路斯',
  CZ: '捷克',
  DK: '丹麦',
  EE: '爱沙尼亚',
  FI: '芬兰',
  FR: '法国',
  DE: '德国',
  EL: '希腊',
  HU: '匈牙利',
  IE: '爱尔兰',
  IT: '意大利',
  LV: '拉脱维亚',
  LT: '立陶宛',
  LU: '卢森堡',
  MT: '马耳他',
  NL: '荷兰',
  PL: '波兰',
  PT: '葡萄牙',
  RO: '罗马尼亚',
  SK: '斯洛伐克',
  SI: '斯洛文尼亚',
  ES: '西班牙',
  SE: '瑞典'
}

// ── 内部辅助 ──

/**
 * 将 AgridataStackedSeries 转换为 PriceSeries（添加 unit 等元信息）。
 */
function toPriceSeries(
  series: AgridataStackedSeries[],
  unit: string,
  source: string,
  frequency: string = '周度'
): PriceSeries[] {
  return series.map((s) => ({
    name: s.name,
    data: s.data.map(([date, value]) => ({ date, value })),
    unit,
    source,
    frequency
  }))
}

/**
 * 按 member_state_code 分组，构建 AgridataStackedSeries。
 *
 * @param rows - 原始数据行（需包含 member_state_code, begin_date, price）
 * @returns 按成员国分组的堆积图系列
 */
function groupByMemberState<
  T extends { member_state_code: string; begin_date: string; price: number }
>(rows: T[]): AgridataStackedSeries[] {
  const stateMap = new Map<string, Map<string, number>>()

  for (const item of rows) {
    if (!stateMap.has(item.member_state_code)) {
      stateMap.set(item.member_state_code, new Map())
    }
    const dateMap = stateMap.get(item.member_state_code)!
    // 同一日期可能有多个产品/品类，取最新值（后者覆盖前者）
    dateMap.set(item.begin_date, item.price)
  }

  return Array.from(stateMap.entries())
    .map(([code, dateMap]) => {
      const name = EU_MEMBER_STATE_NAMES[code] ?? code
      return {
        name,
        data: Array.from(dateMap.entries())
          .sort((a, b) => a[0].localeCompare(b[0]))
          .map(([date, price]): [string, number] => [date, price])
      }
    })
    .sort((a, b) => a.name.localeCompare(b.name, 'zh-CN'))
}

// ── 公开 extractor 函数 ──

/**
 * 从 Agridata 牛肉价格数据中提取活牛价格（product_category = 'liveAnimals'）。
 *
 * 对应 S2 养殖段 —— CountryUpstreamSection 的价格趋势堆积图。
 * 按 member_state_code 分组，每个成员国一条折线。
 *
 * @param data - Agridata 牛肉价格原始数据
 * @returns PriceSeries 数组（可直接用于 buildStackedLineChart）
 */
export function extractAgridataLivePrices(data: AgridataBeefPrice[]): PriceSeries[] {
  if (!data || data.length === 0) return []

  const liveAnimals = data.filter((d) => d.product_category === 'liveAnimals')

  if (liveAnimals.length === 0) return []

  const series = groupByMemberState(liveAnimals)
  return toPriceSeries(series, '€/100Kg', 'Agridata EU', '周度')
}

/**
 * 从 Agridata 牛肉价格数据中提取胴体价格（product_category = 'carcasses'）。
 *
 * 对应 S3 屠宰段 —— CountryMidstreamSection 的价格堆积图。
 * 默认显示 "Adult male indicative price"（成年公牛指示性价格），
 * 若该产品无数据则回退到所有 carcasses 数据。
 *
 * @param data - Agridata 牛肉价格原始数据
 * @param preferredProduct - 优先显示的产品名，默认 "Adult male indicative price"
 * @returns PriceSeries 数组
 */
export function extractAgridataCarcassPrices(
  data: AgridataBeefPrice[],
  preferredProduct: string = 'Adult male indicative price'
): PriceSeries[] {
  if (!data || data.length === 0) return []

  const carcasses = data.filter((d) => d.product_category === 'carcasses')

  if (carcasses.length === 0) return []

  // 优先使用指定产品名，若该产品有数据则按产品筛选
  const preferredData = carcasses.filter((d) => d.product_name === preferredProduct)

  const source = preferredData.length > 0 ? preferredData : carcasses
  const productLabel = preferredData.length > 0 ? preferredProduct : 'carcasses (all)'

  const series = groupByMemberState(source)
  return toPriceSeries(series, '€/100Kg', `Agridata EU — ${productLabel}`, '周度')
}

/**
 * 从 Agridata 谷物价格数据中提取堆积图系列。
 *
 * 对应 S1 饲料段 —— ForageSection 的谷物价格堆积图。
 * 按 member_state_code 分组，可选按产品名筛选。
 *
 * @param data - Agridata 谷物价格原始数据
 * @param productName - 可选按产品名筛选，如 "Feed wheat"；不传则包含全部谷物品种
 * @returns PriceSeries 数组
 */
export function extractAgridataCereals(
  data: AgridataCerealPrice[],
  productName?: string
): PriceSeries[] {
  if (!data || data.length === 0) return []

  const filtered = productName ? data.filter((d) => d.product_name === productName) : data

  if (filtered.length === 0) return []

  const series = groupByMemberState(filtered)
  const label = productName ?? '全部谷物'
  return toPriceSeries(series, '€/tonne', `Agridata EU — ${label}`, '周度')
}

/**
 * 从 Agridata 谷物价格数据中按产品名分组提取多线系列。
 *
 * 用于 ForageSection 中按谷物品种（小麦/玉米/大麦等）分别显示折线，
 * 而不是按成员国分组。适用于需要对比不同谷物品种价格走势的场景。
 *
 * @param data - Agridata 谷物价格原始数据
 * @param memberStateCode - 可选按成员国筛选，如 "EU"；不传取全部成员国的均值
 * @returns PriceSeries 数组（每条线对应一个谷物品种）
 */
export function extractAgridataCerealsByProduct(
  data: AgridataCerealPrice[],
  memberStateCode?: string
): PriceSeries[] {
  if (!data || data.length === 0) return []

  const filtered = memberStateCode
    ? data.filter((d) => d.member_state_code === memberStateCode)
    : data

  if (filtered.length === 0) return []

  // 按 product_name 分组
  const productMap = new Map<string, Map<string, number>>()

  for (const item of filtered) {
    if (!productMap.has(item.product_name)) {
      productMap.set(item.product_name, new Map())
    }
    const dateMap = productMap.get(item.product_name)!
    dateMap.set(item.begin_date, item.price)
  }

  return Array.from(productMap.entries())
    .map(([name, dateMap]) => ({
      name,
      data: Array.from(dateMap.entries())
        .sort((a, b) => a[0].localeCompare(b[0]))
        .map(([date, value]) => ({ date, value })),
      unit: '€/tonne',
      source: `Agridata EU${memberStateCode ? ` — ${memberStateCode}` : ''}`,
      frequency: '周度' as const
    }))
    .sort((a, b) => a.name.localeCompare(b.name))
}

// ── 从 tables 字典提取（兼容 fetcher.ts 的 fetchCountryTables 返回格式） ──

/**
 * 从 tables 字典中提取 Agridata 活牛价格。
 *
 * 使用场景：在 country-aggregator.ts 中，从 fetchCountryTables('europe')
 * 返回的 tables 字典中提取 agridata_beef_prices 表数据。
 *
 * @param tables - fetchCountryTables 返回的 tables 字典
 * @returns PriceSeries 数组
 */
export function extractAgridataLivePricesFromTables(tables: Record<string, any[]>): PriceSeries[] {
  const rows = (tables['agridata_beef_prices'] ?? []) as AgridataBeefPrice[]
  return extractAgridataLivePrices(rows)
}

/**
 * 从 tables 字典中提取 Agridata 胴体价格。
 *
 * @param tables - fetchCountryTables 返回的 tables 字典
 * @returns PriceSeries 数组
 */
export function extractAgridataCarcassPricesFromTables(
  tables: Record<string, any[]>
): PriceSeries[] {
  const rows = (tables['agridata_beef_prices'] ?? []) as AgridataBeefPrice[]
  return extractAgridataCarcassPrices(rows)
}

/**
 * 从 tables 字典中提取 Agridata 谷物价格。
 *
 * @param tables - fetchCountryTables 返回的 tables 字典
 * @param productName - 可选按产品名筛选
 * @returns PriceSeries 数组
 */
export function extractAgridataCerealsFromTables(
  tables: Record<string, any[]>,
  productName?: string
): PriceSeries[] {
  const rows = (tables['agridata_cereal_prices'] ?? []) as AgridataCerealPrice[]
  return extractAgridataCereals(rows, productName)
}
