/**
 * Agridata 数据提取器
 * ===================
 * 将 Agridata EU 原始价格数据转换为图表所需的 PriceSeries 格式。
 *
 * 遵循现有 extractors-core.ts 的模式：
 *   - 输入：tables 字典（Record<string, any[]>）
 *   - 输出：PriceSeries[]（可直接传入 buildStackedLineChart / buildMultiLineChart）
 *
 * 两段映射（对应 PRD 要求）：
 *   - S1 饲料段：extractAgridataCereals() — 谷物价格堆积图
 *   - S2 养殖段：extractAgridataLivePrices() — 活牛价格堆积图
 */

import type { PriceSeries, DairyProductGroup } from '@/types/cattle-global'
import type {
  AgridataBeefPrice,
  AgridataCerealPrice,
  AgridataStackedSeries,
  AgridataDairyPrice,
  AgridataRawMilkPrice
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
 * 从数据行中动态提取价格单位，回退到 fallback 值。
 *
 * 后端 agridata_*_prices 表均返回 price_unit 字段（DDL 默认 '€/100Kg' 或 '€/tonne'）。
 * 优先使用数据中的实际单位，确保未来后端返回其他货币/单位时前端能自适应。
 */
function pickUnit<T extends { price_unit?: string }>(rows: T[], fallback: string): string {
  const found = rows.find((r) => r.price_unit && r.price_unit.trim())
  return found?.price_unit?.trim() || fallback
}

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
 * 从 Agridata 牛肉价格数据中提取活牛价格（Young bulls 品类）。
 *
 * 对应 S2 养殖段 —— CountryUpstreamSection 的价格趋势多线图。
 * 按 member_state_code 分组，每个成员国一条折线。
 *
 * 注：Agridata /api/beef/prices 返回的 product_category 为具体牛只类型
 *（Young bulls / Cows / Heifers / Steers / Bulls 等），非 liveAnimals/carcasses
 * 枚举。选择 Young bulls 作为代表性活牛价格指标。
 *
 * @param data - Agridata 牛肉价格原始数据
 * @returns PriceSeries 数组（可直接用于 buildMultiLineChart）
 */
export function extractAgridataLivePrices(data: AgridataBeefPrice[]): PriceSeries[] {
  if (!data || data.length === 0) return []

  const youngBulls = data.filter((d) => d.product_category === 'Young bulls')

  if (youngBulls.length === 0) return []

  const series = groupByMemberState(youngBulls)
  return toPriceSeries(series, pickUnit(youngBulls, '€/100Kg'), 'Agridata EU', '周度')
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
  return toPriceSeries(series, pickUnit(filtered, '€/tonne'), `Agridata EU — ${label}`, '周度')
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
      unit: pickUnit(filtered, '€/tonne'),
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
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function extractAgridataLivePricesFromTables(tables: Record<string, any[]>): PriceSeries[] {
  const rows = (tables['agridata_beef_prices'] ?? []) as AgridataBeefPrice[]
  return extractAgridataLivePrices(rows)
}

/**
 * 从 tables 字典中提取 Agridata 谷物价格。
 *
 * @param tables - fetchCountryTables 返回的 tables 字典
 * @param productName - 可选按产品名筛选
 * @returns PriceSeries 数组
 */
export function extractAgridataCerealsFromTables(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  tables: Record<string, any[]>,
  productName?: string
): PriceSeries[] {
  const rows = (tables['agridata_cereal_prices'] ?? []) as AgridataCerealPrice[]
  return extractAgridataCereals(rows, productName)
}

// ── 胴体价格提取器 ──

/**
 * 从 Agridata 牛肉价格数据中提取胴体价格（carcasses 品类）。
 *
 * 对应 S4 消费段 —— 按成员国展示牛肉胴体周度价格趋势。
 * 与 extractAgridataLivePrices（Young bulls）互补，覆盖 Agridata 牛肉价格
 * 的 carcasses 维度。
 *
 * @param data - Agridata 牛肉价格原始数据
 * @returns PriceSeries 数组
 */
export function extractAgridataCarcassPrices(data: AgridataBeefPrice[]): PriceSeries[] {
  if (!data || data.length === 0) return []

  const carcasses = data.filter((d) => d.product_category === 'Young bulls')

  if (carcasses.length === 0) return []

  const series = groupByMemberState(carcasses)
  return toPriceSeries(series, pickUnit(carcasses, '€/100Kg'), 'Agridata EU', '周度')
}

/**
 * 从 tables 字典中提取 Agridata 胴体价格。
 *
 * @param tables - fetchCountryTables 返回的 tables 字典
 * @returns PriceSeries 数组
 */
export function extractAgridataCarcassPricesFromTables(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  tables: Record<string, any[]>
): PriceSeries[] {
  const rows = (tables['agridata_beef_prices'] ?? []) as AgridataBeefPrice[]
  return extractAgridataCarcassPrices(rows)
}

// ── 乳制品价格提取器 ──

/** 乳制品产品名 → 中文标签映射 */
const DAIRY_PRODUCT_LABELS: Record<string, string> = {
  BUTTER: '黄油',
  SMP: '脱脂奶粉',
  WMP: '全脂奶粉',
  WHEYPOWDER: '乳清粉',
  EDAM: '伊丹奶酪',
  GOUDA: '高达奶酪',
  EMMENTAL: '埃曼塔尔奶酪',
  CHEDDAR: '切达奶酪',
  'DRINKING MILK': '饮用奶',
  CREAM: '稀奶油',
  BUTTEROIL: '无水黄油',
  'Raw milk': '原料奶',
  'Organic raw milk': '有机原料奶'
}

/**
 * 汇总区域代码（非单一成员国，作为参考线保留在图表中）。
 * 这些代码在 EU_MEMBER_STATE_NAMES 中没有对应中文国名。
 */
const DAIRY_AGGREGATE_NAMES: Record<string, string> = {
  EU: '欧盟均值',
  'EU+UK': '欧盟+英国',
  'EU-UK': '欧盟不含英国',
  EU27: '欧盟27国',
  EU27_2020: '欧盟27国(2020)',
  EU28: '欧盟28国',
  UK: '英国',
  GB: '英国'
}

/**
 * 将成员国代码转换为中文显示名。
 * 优先使用 EU_MEMBER_STATE_NAMES，回退到 DAIRY_AGGREGATE_NAMES。
 */
function memberCodeToLabel(code: string): string {
  return EU_MEMBER_STATE_NAMES[code] ?? DAIRY_AGGREGATE_NAMES[code] ?? code
}

/**
 * 通用分组函数：将原始行按 product_name 分组，每组再按 member_state_code 分线。
 *
 * @param rows - 原始数据行
 * @param unit - 价格单位
 * @param source - 数据源标签
 * @param frequency - 频率标签
 * @returns DairyProductGroup 数组
 */
function groupDairyByProduct<
  T extends { member_state_code: string; product_name: string; begin_date: string; price: number }
>(rows: T[], unit: string, source: string, frequency: string): DairyProductGroup[] {
  if (!rows || rows.length === 0) return []

  // 按 product_name 分组
  const productMap = new Map<string, Map<string, Map<string, number>>>()

  for (const row of rows) {
    if (!productMap.has(row.product_name)) {
      productMap.set(row.product_name, new Map())
    }
    const stateMap = productMap.get(row.product_name)!
    if (!stateMap.has(row.member_state_code)) {
      stateMap.set(row.member_state_code, new Map())
    }
    const dateMap = stateMap.get(row.member_state_code)!
    // 同一日期取最新值
    dateMap.set(row.begin_date, row.price)
  }

  const groups: DairyProductGroup[] = []

  for (const [productName, stateMap] of productMap) {
    const series: PriceSeries[] = []

    for (const [stateCode, dateMap] of stateMap) {
      const data = Array.from(dateMap.entries())
        .sort((a, b) => a[0].localeCompare(b[0]))
        .map(([date, value]) => ({ date, value }))

      series.push({
        name: memberCodeToLabel(stateCode),
        data,
        unit,
        source,
        frequency
      })
    }

    // 按中文名排序
    series.sort((a, b) => a.name.localeCompare(b.name, 'zh-CN'))

    groups.push({
      productName,
      productLabel: DAIRY_PRODUCT_LABELS[productName] ?? productName,
      series
    })
  }

  // 按中文标签排序
  groups.sort((a, b) => a.productLabel.localeCompare(b.productLabel, 'zh-CN'))

  return groups
}

/**
 * 从 tables 字典中提取 Agridata 乳制品价格（按产品分组）。
 *
 * 数据来源：agridata_dairy_prices 表
 * 产品种类：BUTTER / SMP / WMP / WHEYPOWDER / EDAM / GOUDA / EMMENTAL / CHEDDAR /
 *           DRINKING MILK / CREAM / BUTTEROIL（共 11 种）
 * 每种产品包含 25 个成员国/地区的周度价格趋势。
 *
 * @param tables - fetchCountryTables 返回的 tables 字典
 * @returns DairyProductGroup 数组（每组含一个产品的各成员国 PriceSeries）
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function extractAgridataDairyFromTables(tables: Record<string, any[]>): DairyProductGroup[] {
  const rows = (tables['agridata_dairy_prices'] ?? []) as AgridataDairyPrice[]
  if (!rows || rows.length === 0) return []

  // 统一字段名：后端原始字段为 member_state_code / product_name / begin_date / price
  const normalized = rows.map((r) => ({
    member_state_code: r.member_state_code ?? r.country ?? '',
    product_name: r.product_name ?? '',
    begin_date: r.begin_date ?? r.report_date ?? '',
    price: r.price ?? r.price_eur_per_100kg ?? 0,
    price_unit: r.price_unit ?? ''
  }))

  return groupDairyByProduct(normalized, pickUnit(normalized, '€/100Kg'), 'Agridata EU', '周度')
}

/**
 * 从 tables 字典中提取 Agridata 原料奶价格（按产品分组）。
 *
 * 数据来源：agridata_raw_milk_prices 表
 * 产品种类：Raw milk / Organic raw milk（共 2 种）
 * 每种产品包含 30 个成员国/地区的月度价格趋势。
 *
 * @param tables - fetchCountryTables 返回的 tables 字典
 * @returns DairyProductGroup 数组
 */
export function extractAgridataRawMilkFromTables(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  tables: Record<string, any[]>
): DairyProductGroup[] {
  const rows = (tables['agridata_raw_milk_prices'] ?? []) as AgridataRawMilkPrice[]
  if (!rows || rows.length === 0) return []

  const normalized = rows.map((r) => ({
    member_state_code: r.member_state_code ?? r.country ?? '',
    product_name: r.product_name ?? '',
    begin_date: r.begin_date ?? r.report_date ?? '',
    price: r.price ?? r.price_eur_per_100kg ?? 0,
    price_unit: r.price_unit ?? ''
  }))

  return groupDairyByProduct(normalized, pickUnit(normalized, '€/100Kg'), 'Agridata EU', '月度')
}
