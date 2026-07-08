/**
 * 国家维度数据聚合器
 * ===================
 * 纯函数，按国家维度从多个数据源 DB 聚合数据。
 *
 * 数据来源分两类：
 *   1. 本国 DB（如 cattle_brazil）—— 该国专属的数据表
 *   2. 跨国 DB（如 cattle_comtrade, cattle_fao）—— 按国家字段过滤
 *   3. (已废弃) cattle_owid —— DB 已删除，2026-07-08 全量清理
 *
 * 所有数据经过 data-cleaner 清洗后合并为 CountryAggregatedData。
 */

import type {
  CountryId,
  CountryAggregatedData,
  BrazilAggregatedData,
  B3ContractGroup,
  ChartMeta,
  PricePoint,
  PriceSeries,
  OHLCPoint,
  CalendarHeatmapPoint,
  ProductionItem,
  ProductionStackItem,
  TradeFlowItem,
  TradePartnerItem,
  NetTradeItem,
  KpiItem,
} from '@/types/cattle-global'
import { applyCleaning } from './data-cleaner'
import { getSourceTables, getTableData, DEPRECATED_SOURCES } from '@/api/market/cattle-global'

// ── 国家到后端 source_name 的映射（不含 cattle_ 前缀）──

const COUNTRY_DB_MAP: Record<CountryId, string> = {
  brazil: 'brazil',
  argentina: 'argentina',
  uruguay: 'uruguay',
  usa: 'usa',
  canada: 'canada',
  australia: 'australia',
  new_zealand: 'new_zealand',
  europe: 'europe',
}

// ── 跨国源过滤配置 ──

interface CrossSourceFilter {
  sourceDb: string
  tableName: string
  column: string
  value: string
}

const CROSS_SOURCE_FILTERS: Record<CountryId, CrossSourceFilter[]> = {
  brazil: [
    { sourceDb: 'owid', tableName: 'owid_beef_production', column: 'entity', value: 'Brazil' },
    { sourceDb: 'owid', tableName: 'owid_cattle_stocks', column: 'entity', value: 'Brazil' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '巴西' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Brazil' },
  ],
  argentina: [
    { sourceDb: 'owid', tableName: 'owid_beef_production', column: 'entity', value: 'Argentina' },
    { sourceDb: 'owid', tableName: 'owid_cattle_stocks', column: 'entity', value: 'Argentina' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '阿根廷' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Argentina' },
  ],
  uruguay: [
    { sourceDb: 'owid', tableName: 'owid_beef_production', column: 'entity', value: 'Uruguay' },
    { sourceDb: 'owid', tableName: 'owid_cattle_stocks', column: 'entity', value: 'Uruguay' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '乌拉圭' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Uruguay' },
  ],
  usa: [
    { sourceDb: 'owid', tableName: 'owid_beef_production', column: 'entity', value: 'United States' },
    { sourceDb: 'owid', tableName: 'owid_cattle_stocks', column: 'entity', value: 'United States' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '美国' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'United States of America' },
  ],
  canada: [
    { sourceDb: 'owid', tableName: 'owid_beef_production', column: 'entity', value: 'Canada' },
    { sourceDb: 'owid', tableName: 'owid_cattle_stocks', column: 'entity', value: 'Canada' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '加拿大' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Canada' },
  ],
  australia: [
    { sourceDb: 'owid', tableName: 'owid_beef_production', column: 'entity', value: 'Australia' },
    { sourceDb: 'owid', tableName: 'owid_cattle_stocks', column: 'entity', value: 'Australia' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '澳大利亚' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Australia' },
  ],
  new_zealand: [
    { sourceDb: 'owid', tableName: 'owid_beef_production', column: 'entity', value: 'New Zealand' },
    { sourceDb: 'owid', tableName: 'owid_cattle_stocks', column: 'entity', value: 'New Zealand' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '新西兰' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'New Zealand' },
  ],
  europe: [],
}

// ── 各国家各指标的 ChartMeta 映射 ──

interface CountryMetaSet {
  price: ChartMeta
  slaughter: ChartMeta
  futures: ChartMeta
  inventory: ChartMeta
  production: ChartMeta
  trade: ChartMeta
}

const COUNTRY_META_MAP: Record<CountryId, CountryMetaSet> = {
  brazil: {
    price: { frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' },
    slaughter: { frequency: '月度', source: 'IPEA', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
  argentina: {
    price: { frequency: '月度', source: 'MAGyP', unit: 'ARS/kg' },
    slaughter: { frequency: '月度', source: 'MAGyP', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
  uruguay: {
    price: { frequency: '月度', source: 'INAC', unit: 'USD/kg' },
    slaughter: { frequency: '月度', source: 'INAC', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
  usa: {
    price: { frequency: '月度', source: 'USDA NASS', unit: 'USD/cwt' },
    slaughter: { frequency: '年度', source: 'USDA', unit: '吨' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'USDA', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
  canada: {
    price: { frequency: '月度', source: 'StatCan', unit: 'CAD/头' },
    slaughter: { frequency: '年度', source: 'OWID', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '半年度', source: 'StatCan', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
  australia: {
    price: { frequency: '月度', source: 'ABS', unit: '指数' },
    slaughter: { frequency: '季度', source: 'MLA', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
  new_zealand: {
    price: { frequency: '年度', source: 'NZ Statistics', unit: '头' },
    slaughter: { frequency: '年度', source: 'NZ Statistics', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
  europe: {
    price: { frequency: '年度', source: 'Eurostat', unit: '吨' },
    slaughter: { frequency: '年度', source: 'Eurostat', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' },
  },
}

// ── 辅助：将 API 返回的二维数组 + 列名转为 Record<string, any>[] ──

function rowsToRecords(columns: { name: string; type: string }[], rows: any[][]): Record<string, any>[] {
  return rows.map(row => {
    const record: Record<string, any> = {}
    columns.forEach((col, idx) => {
      record[col.name] = row[idx] ?? null
    })
    return record
  })
}

// ── 获取表数据（带清洗，智能分页：最多4页=2000行，避免大表性能问题）──
// D2 修复：返回 truncated 和 totalExpected 字段，标识数据是否被截断

async function fetchAllPages(
  source: string,
  table: string,
  maxPages = 4
): Promise<{
  columns: { name: string; type: string }[]
  rows: any[][]
  truncated: boolean
  totalExpected: number
}> {
  let page = 1
  const pageSize = 500
  let allRows: any[][] = []
  let columns: { name: string; type: string }[] = []
  let total = 0

  do {
    const queryResult = await getTableData(source, table, page, pageSize)
    columns = queryResult.columns
    allRows = allRows.concat(queryResult.rows)
    total = queryResult.total
    page++
  } while (allRows.length < total && allRows.length > 0 && page <= maxPages)

  const truncated = allRows.length < total
  return { columns, rows: allRows, truncated, totalExpected: total }
}

// fetchCountryTables：适配 fetchAllPages 新返回值，收集截断告警

async function fetchCountryTables(
  countryId: CountryId
): Promise<{ data: Record<string, any[]>; warnings: string[] }> {
  const dbName = COUNTRY_DB_MAP[countryId]
  const tables = await getSourceTables(dbName)
  const warnings: string[] = []
  const result: Record<string, any[]> = {}

  for (const table of tables) {
    try {
      if (table.startsWith('_meta') || table === 'fetch_state' || table === 'import_log' || table === 'sqlite_sequence') {
        continue
      }
      const { columns, rows, truncated, totalExpected } = await fetchAllPages(dbName, table)
      if (truncated) {
        warnings.push(`表 ${table} 数据已截断，仅显示 ${rows.length}/${totalExpected} 行`)
      }
      const records = rowsToRecords(columns, rows)
      const cleaned = applyCleaning(dbName, table, records)
      result[table] = cleaned
    } catch {
      result[table] = []
    }
  }
  return { data: result, warnings }
}

// ── 获取跨国数据源中属于该国的数据 ──
// D3 修复：使用 Promise.allSettled 替代逐个 try-catch，返回 errors 数组

async function fetchCrossSourceData(
  countryId: CountryId
): Promise<{ data: Record<string, any[]>; errors: string[] }> {
  const filters = CROSS_SOURCE_FILTERS[countryId] || []
  const errors: string[] = []
  const result: Record<string, any[]> = {}

  // 跳过已废弃的数据源（如 owid，DB 已删除）
  const activeFilters = filters.filter(f => !DEPRECATED_SOURCES.has(f.sourceDb))

  // 记录被跳过的废弃源，作为告警信息
  for (const f of filters) {
    if (DEPRECATED_SOURCES.has(f.sourceDb)) {
      errors.push(`数据源 ${f.sourceDb}/${f.tableName} 已废弃，跳过加载`)
    }
  }

  const settled = await Promise.allSettled(
    activeFilters.map(async (filter) => {
      const { columns, rows } = await fetchAllPages(filter.sourceDb, filter.tableName)
      const records = rowsToRecords(columns, rows)
      const filtered = records.filter(r => r[filter.column] === filter.value)
      const cleaned = applyCleaning(filter.sourceDb, filter.tableName, filtered)
      const key = `cattle_${filter.sourceDb}__${filter.tableName}`
      return { key, cleaned }
    })
  )

  settled.forEach((res, idx) => {
    if (res.status === 'fulfilled') {
      result[res.value.key] = res.value.cleaned
    } else {
      const filter = activeFilters[idx]
      errors.push(`数据源 ${filter.sourceDb}/${filter.tableName} 加载失败`)
    }
  })

  return { data: result, errors }
}

// ── 主聚合函数 ──

/**
 * 按国家聚合所有数据
 * 返回 CountryAggregatedData，供各子 Tab 组件使用。
 * 包含 warnings（截断告警 + 跨源失败信息）和各图表的 meta 元数据。
 */
export async function aggregateCountryData(countryId: CountryId): Promise<CountryAggregatedData> {
  const [countryResult, crossResult] = await Promise.all([
    fetchCountryTables(countryId),
    fetchCrossSourceData(countryId),
  ])

  // 合并所有数据
  const allTables = { ...countryResult.data, ...crossResult.data }

  // 合并告警：截断告警 + 跨源失败
  const warnings: string[] = [...countryResult.warnings, ...crossResult.errors]

  // 获取该国家的元数据映射
  const meta = COUNTRY_META_MAP[countryId]

  // 构建聚合数据
  return {
    countryId,
    warnings,
    overview: {
      kpis: extractKpis(countryId, allTables),
      priceTrend: extractPriceTrend(countryId, allTables),
      priceTrendMeta: meta.price,
      slaughterProduction: extractSlaughterProduction(countryId, allTables),
      slaughterProductionMeta: meta.slaughter,
      inventory: extractInventory(countryId, allTables),
      inventoryMeta: meta.inventory,
    },
    price: {
      multiLine: extractMultiLinePrices(countryId, allTables, meta.price),
      multiLineMeta: meta.price,
      ohlc: extractOhlc(countryId, allTables),
      ohlcMeta: meta.futures,
      calendarHeatmap: extractCalendarHeatmap(countryId, allTables),
      calendarHeatmapMeta: meta.price,
    },
    production: {
      stacked: extractStackedSlaughter(countryId, allTables),
      stackedMeta: meta.slaughter,
      area: extractProductionArea(countryId, allTables),
      areaMeta: meta.production,
      dualLine: extractDualLine(countryId, allTables),
      dualLineMeta: meta.slaughter,
    },
    trade: {
      mixed: extractTradeFlow(countryId, allTables),
      mixedMeta: meta.trade,
      partners: extractTradePartners(countryId, allTables),
      partnersMeta: meta.trade,
      netTrade: extractNetTrade(countryId, allTables),
      netTradeMeta: meta.trade,
    },
  }
}

// ── 通用辅助函数 ──

/** 安全取表数据，不存在时返回空数组 */
function tbl(tables: Record<string, any[]>, name: string): any[] {
  return tables[name] ?? []
}

/** 安全转数字 */
function num(v: any): number {
  if (v == null) return 0
  const n = Number(v)
  return isNaN(n) ? 0 : n
}

/** 按日期升序排序 */
function sortByDate<T extends { date: string }>(arr: T[]): T[] {
  return arr.sort((a, b) => a.date.localeCompare(b.date))
}

/** 归一化日期：YYYY-MM-DD / YYYY-MM / YYYY-QN / YYYY → YYYY-MM-DD */
function normDate(d: string): string {
  if (!d) return ''
  const s = String(d).slice(0, 10)
  // YYYY-MM-DD
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10)
  // YYYY-MM
  if (/^\d{4}-\d{2}$/.test(s)) return s + '-01'
  // YYYY-QN → 转为季度首月
  const qm = s.match(/^(\d{4})-Q([1-4])$/)
  if (qm) {
    const month = (parseInt(qm[2]) - 1) * 3 + 1
    return `${qm[1]}-${String(month).padStart(2, '0')}-01`
  }
  // YYYY 仅年份 → YYYY-01-01
  if (/^\d{4}$/.test(s)) return s + '-01-01'
  return s
}

/** 计算同比变化率 */
function yoy(curr: number, prev: number): { yoy: number | null; trend: 'up' | 'down' | 'flat' } {
  if (!prev || !curr) return { yoy: null, trend: 'flat' }
  const pct = ((curr - prev) / prev) * 100
  return { yoy: Math.round(pct * 10) / 10, trend: pct > 0.5 ? 'up' : pct < -0.5 ? 'down' : 'flat' }
}

// ── 1. extractKpis ──

function extractKpis(countryId: CountryId, tables: Record<string, any[]>): KpiItem[] {
  const kpis: KpiItem[] = []

  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 owidProd/owidStocks 优先逻辑（牛肉产量/牛存栏量 KPI）已废弃，
  // OWID 数据源不再加载，下面直接进入 comtrade + 国别 fallback。

  // 从 comtrade 提取出口额 KPI
  const comtrade = tbl(tables, 'cattle_comtrade__comtrade_trade')
  if (comtrade.length) {
    const exports = comtrade.filter(r => r.flow === 'X')
    if (exports.length) {
      const byYear: Record<number, number> = {}
      for (const r of exports) {
        const y = num(r.year)
        byYear[y] = (byYear[y] || 0) + num(r.value_usd)
      }
      const years = Object.keys(byYear).map(Number).sort((a, b) => b - a)
      if (years.length >= 2) {
        const curr = byYear[years[0]]
        const prev = byYear[years[1]]
        const { yoy: y, trend } = yoy(curr, prev)
        kpis.push({ label: '出口额', value: curr, unit: 'USD', yoy: y, yoyLabel: `vs ${years[1]}`, trend })
      }
    }
  }

  // 国家专属 KPI
  switch (countryId) {
    case 'brazil': {
      const cepea = tbl(tables, 'cepea_precos')
      if (cepea.length) {
        const valid = cepea.filter(r => r.brl_arroba != null).sort((a, b) => b.data?.localeCompare(a.data || '') || 0)
        if (valid.length) kpis.push({ label: '活牛价格', value: num(valid[0].brl_arroba), unit: 'BRL/arroba', yoy: null, yoyLabel: null, trend: 'flat' })
      }
      break
    }
    case 'argentina': {
      const indicators = tbl(tables, 'magyp_cattle_indicators')
      if (indicators.length) {
        const sorted = [...indicators].sort((a, b) => (b.period || '').localeCompare(a.period || ''))
        const latest = sorted[0]
        kpis.push({ label: '屠宰量', value: num(latest['TRANSFORMACIÓN / Faena Total País (Cabezas)']), unit: '头', yoy: null, yoyLabel: null, trend: 'flat' })
        kpis.push({ label: '牛肉产量', value: num(latest['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)']), unit: '千吨', yoy: null, yoyLabel: null, trend: 'flat' })
      }
      break
    }
  }

  return kpis.slice(0, 6)
}

// ── 2. extractPriceTrend ──

function extractPriceTrend(countryId: CountryId, tables: Record<string, any[]>): PricePoint[] {
  let raw: { date: string; value: number }[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'cepea_precos')
      raw = t.filter(r => r.brl_arroba != null).map(r => ({ date: normDate(r.data), value: num(r.brl_arroba) }))
      break
    }
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_price')
      raw = t.map(r => ({ date: normDate(r.period), value: num(r['NOVILLOS / Precio (KgVivo en Pesos)']) }))
      break
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_precios').filter(r => r.categoria === 'Novillos gordos' && r.tipo_precio === 'En pie')
      raw = t.map(r => ({ date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`), value: num(r.value) }))
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_livestock_prices').filter(r => r.commodity_desc === 'Cattle' && r.attribute_desc?.includes('Steers'))
      raw = t.map(r => ({ date: normDate(`${r.year_id}-${String(r.month_id).padStart(2, '0')}`), value: num(r.amount) }))
      break
    }
    case 'australia': {
      const t = tbl(tables, 'aus_export_price_idx').filter(r => r.index === 'Meat and edible meat offal' && r.measure === 'Index Number')
      raw = t.map(r => ({ date: normDate(r.period), value: num(r.value) }))
      break
    }
    case 'canada': {
      const t = tbl(tables, 'statcan_livestock_value_per_head').filter(r => r.GEO === 'Canada' && r.Livestock?.includes('cattle'))
      raw = t.map(r => ({ date: normDate(r.REF_DATE), value: num(r.VALUE) }))
      break
    }
    case 'new_zealand': {
      const t = tbl(tables, 'nz_livestock').filter(r => r.livestock?.includes('Beef'))
      raw = t.map(r => {
        const ym = String(r.year || '').match(/(\d{4})/)
        return { date: ym ? normDate(ym[1]) : '', value: num(r.value) }
      }).filter(r => r.date)
      break
    }
    case 'europe': {
      const t = tbl(tables, 'euro_meat_prod').filter(r => r.meat_zh?.includes('牛'))
      const seen = new Map<string, number>()
      for (const r of t) {
        const d = normDate(r.period || String(r.year))
        seen.set(d, (seen.get(d) || 0) + num(r.value))
      }
      raw = Array.from(seen.entries()).map(([date, value]) => ({ date, value }))
      break
    }
  }

  return sortByDate(raw.map(r => ({ date: r.date, value: r.value })))
}

// ── 3. extractSlaughterProduction ──

function extractSlaughterProduction(countryId: CountryId, tables: Record<string, any[]>): ProductionItem[] {
  let raw: { date: string; slaughter: number; production: number; inventory: number }[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'ipea_abate12_abqubo12')
      raw = t.map(r => ({ date: normDate(r.refdate), slaughter: num(r.value), production: 0, inventory: 0 }))
      break
    }
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_slaughter')
      raw = t.map(r => ({
        date: normDate(r.period),
        slaughter: num(r['TRANSFORMACIÓN / Faena Total País (Cabezas)']),
        production: num(r['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)']) * 1000,
        inventory: 0,
      }))
      break
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_faena_bovinos_mensual')
      raw = t.map(r => ({ date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`), slaughter: num(r.total), production: 0, inventory: 0 }))
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_meat_supply').filter(r => r.commodity_desc === 'Beef' && r.attribute_desc === 'Commercial Production')
      const byYear: Record<string, number> = {}
      for (const r of t) byYear[r.year_id] = (byYear[r.year_id] || 0) + num(r.amount)
      raw = Object.entries(byYear).map(([year, val]) => ({ date: normDate(year), slaughter: 0, production: val, inventory: 0 }))
      break
    }
    case 'australia': {
      const t = tbl(tables, 'aus_slaughter_v2').filter(r => r.lstock_slaught?.includes('Bulls') && r.state === 'Australia')
      const byPeriod: Record<string, number> = {}
      for (const r of t) byPeriod[r.period] = (byPeriod[r.period] || 0) + num(r.value)
      raw = Object.entries(byPeriod).map(([period, val]) => ({ date: normDate(period), slaughter: val * 1000, production: 0, inventory: 0 }))
      break
    }
    case 'canada': {
      const t = tbl(tables, 'statcan_cattle_supply_disp').filter(r => r.GEO === 'Canada' && r.Supply_and_disposition_of_cattle?.includes('Total supply'))
      raw = t.map(r => ({ date: normDate(r.REF_DATE), slaughter: 0, production: num(r.VALUE), inventory: 0 }))
      break
    }
    case 'new_zealand': {
      const t = tbl(tables, 'nz_weekly_slaughter').filter(r => r.type === 'Cattle' && r.category === 'Main')
      const bySeason: Record<string, number> = {}
      for (const r of t) {
        const key = r.season?.split('-')[0] || ''
        bySeason[key] = (bySeason[key] || 0) + num(r.thiscumulative)
      }
      raw = Object.entries(bySeason).map(([year, val]) => ({ date: normDate(year), slaughter: val, production: 0, inventory: 0 }))
      break
    }
    case 'europe': {
      const t = tbl(tables, 'euro_slaughter').filter(r => r.animals_zh?.includes('活牛'))
      const seen = new Map<string, number>()
      for (const r of t) {
        const d = normDate(String(r.year))
        seen.set(d, (seen.get(d) || 0) + num(r.value))
      }
      raw = Array.from(seen.entries()).map(([date, slaughter]) => ({ date, slaughter, production: 0, inventory: 0 }))
      break
    }
  }

  return sortByDate(raw.map(r => ({ date: r.date, slaughter: r.slaughter, production: r.production, inventory: r.inventory })))
}

// ── 4. extractInventory ──

function extractInventory(countryId: CountryId, tables: Record<string, any[]>): ProductionItem[] {
  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 `cattle_owid__owid_cattle_stocks` 优先逻辑已废弃（OWID 表不再加载），
  // 直接进入国别 fallback。

  // 回退到本国表
  switch (countryId) {
    case 'canada': {
      const t = tbl(tables, 'statcan_cattle_inventory').filter(r => r.GEO === 'Canada' && r.Livestock === 'Total cattle')
      return sortByDate(t.map(r => ({ date: normDate(r.REF_DATE), slaughter: 0, production: 0, inventory: num(r.VALUE) })))
    }
    case 'new_zealand': {
      const t = tbl(tables, 'nz_livestock').filter(r => r.livestock?.includes('Beef') && r.area === 'New Zealand')
      return sortByDate(t.map(r => {
        const ym = String(r.year || '').match(/(\d{4})/)
        return { date: ym ? normDate(ym[1]) : '', slaughter: 0, production: 0, inventory: num(r.value) }
      }).filter(r => r.date))
    }
    // europe: euro_cattle_herds 表已从后端移除，无可用存栏数据源
  }

  return []
}

// ── 5. extractMultiLinePrices ──
// 接受 meta 参数，为每个 PriceSeries 补充 frequency 和 source

function extractMultiLinePrices(
  countryId: CountryId,
  tables: Record<string, any[]>,
  meta: ChartMeta
): PriceSeries[] {
  const series: PriceSeries[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'cepea_precos')
      const byIndicador = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        if (r.brl_arroba == null) continue
        const key = r.indicador || 'Unknown'
        if (!byIndicador.has(key)) byIndicador.set(key, [])
        byIndicador.get(key)!.push({ date: normDate(r.data), value: num(r.brl_arroba) })
      }
      for (const [name, data] of byIndicador) {
        if (data.length > 5) series.push({ name, data: sortByDate(data), unit: 'BRL/arroba', frequency: meta.frequency, source: meta.source })
      }
      break
    }
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_price')
      const cols = ['TERNERO / Precio (KgVivo en Pesos)', 'NOVILLOS / Precio (KgVivo en Pesos)', 'NOVILLOS / Precio (Kg Vivo en Dólares)']
      for (const col of cols) {
        const data = t.map(r => ({ date: normDate(r.period), value: num(r[col]) })).filter(r => r.value > 0)
        if (data.length > 5) series.push({ name: col.split('/')[0].trim(), data: sortByDate(data), unit: col.includes('Dólares') ? 'USD/kg' : 'ARS/kg', frequency: meta.frequency, source: meta.source })
      }
      break
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_precios')
      const byCat = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = `${r.categoria} (${r.tipo_precio})`
        if (!byCat.has(key)) byCat.set(key, [])
        byCat.get(key)!.push({ date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`), value: num(r.value) })
      }
      for (const [name, data] of byCat) {
        if (data.length > 5) series.push({ name, data: sortByDate(data), unit: 'USD/kg', frequency: meta.frequency, source: meta.source })
      }
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_livestock_prices').filter(r => r.commodity_desc === 'Cattle')
      const byAttr = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = r.attribute_desc || 'Unknown'
        if (!byAttr.has(key)) byAttr.set(key, [])
        byAttr.get(key)!.push({ date: normDate(`${r.year_id}-${String(r.month_id).padStart(2, '0')}`), value: num(r.amount) })
      }
      for (const [name, data] of byAttr) {
        if (data.length > 5) series.push({ name, data: sortByDate(data), unit: 'USD/cwt', frequency: meta.frequency, source: meta.source })
      }
      break
    }
    case 'australia': {
      const t = tbl(tables, 'aus_export_price_idx')
      const byIdx = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        if (r.measure !== 'Index Number') continue
        const key = r.index || 'Unknown'
        if (!byIdx.has(key)) byIdx.set(key, [])
        byIdx.get(key)!.push({ date: normDate(r.period), value: num(r.value) })
      }
      for (const [name, data] of byIdx) {
        if (data.length > 5) series.push({ name, data: sortByDate(data), unit: 'Index', frequency: meta.frequency, source: meta.source })
      }
      break
    }
  }

  return series.slice(0, 8)
}

// ── 6. extractOhlc ──

function extractOhlc(countryId: CountryId, tables: Record<string, any[]>): OHLCPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'b3_bgi_futures')
      return sortByDate(t
        .filter(r => r.open != null && r.close != null)
        .map(r => ({
          date: normDate(r.refdate),
          open: num(r.open), high: num(r.high), low: num(r.low), close: num(r.close),
        })))
    }
  }
  return []
}

// ── 7. extractCalendarHeatmap ──

function extractCalendarHeatmap(countryId: CountryId, tables: Record<string, any[]>): CalendarHeatmapPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'cepea_precos')
      return t.filter(r => r.brl_arroba != null && r.data)
        .map(r => ({ date: normDate(r.data), value: num(r.brl_arroba) }))
        .sort((a, b) => a.date.localeCompare(b.date))
    }
  }
  // 无日度数据的国家，从月度价格生成（每月15日）
  const priceTrend = extractPriceTrend(countryId, tables)
  return priceTrend.map(r => ({
    date: r.date.replace(/-01$/, '-15'),
    value: r.value,
  }))
}

// ── 8. extractStackedSlaughter ──

function extractStackedSlaughter(countryId: CountryId, tables: Record<string, any[]>): ProductionStackItem[] {
  let raw: { date: string; categories: Record<string, number> }[] = []

  switch (countryId) {
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_slaughter')
      raw = t.map(r => ({
        date: normDate(r.period),
        categories: {
          'Vaquillonas': num(r['CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas']),
          'Vacas': num(r['CLASIFICACIÓN POR SEXO Y EDAD / Vacas']),
          'Novillitos': num(r['CLASIFICACIÓN POR SEXO Y EDAD / Novillitos']),
          'Novillos': num(r['CLASIFICACIÓN POR SEXO Y EDAD / Novillos']),
          'Toros': num(r['CLASIFICACIÓN POR SEXO Y EDAD / Toros']),
        },
      }))
      break
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_faena_bovinos_mensual')
      raw = t.map(r => ({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        categories: {
          'Novillos': num(r.novillos),
          'Vacas': num(r.vacas),
          'Terneros': num(r.terneros),
          'Toros': num(r.toros),
        },
      }))
      break
    }
    case 'australia': {
      const t = tbl(tables, 'aus_slaughter_v2').filter(r => r.state === 'Australia')
      const byPeriod = new Map<string, Record<string, number>>()
      for (const r of t) {
        const key = r.period
        if (!byPeriod.has(key)) byPeriod.set(key, {})
        const cat = r.lstock_slaught || 'Other'
        byPeriod.get(key)![cat] = (byPeriod.get(key)![cat] || 0) + num(r.value) * 1000
      }
      raw = Array.from(byPeriod.entries()).map(([period, categories]) => ({ date: normDate(period), categories }))
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_meat_supply').filter(r => r.commodity_desc === 'Beef')
      const byYear = new Map<string, Record<string, number>>()
      for (const r of t) {
        const key = r.year_id
        if (!byYear.has(key)) byYear.set(key, {})
        const cat = r.attribute_desc || 'Other'
        byYear.get(key)![cat] = (byYear.get(key)![cat] || 0) + num(r.amount)
      }
      raw = Array.from(byYear.entries()).map(([year, categories]) => ({ date: normDate(year), categories }))
      break
    }
    default: {
      // 从 extractSlaughterProduction 构建简单的单类别堆叠
      const sp = extractSlaughterProduction(countryId, tables)
      raw = sp.map(r => ({ date: r.date, categories: { '屠宰量': r.slaughter } }))
    }
  }

  return sortByDate(raw)
}

// ── 9. extractProductionArea ──

function extractProductionArea(countryId: CountryId, tables: Record<string, any[]>): PricePoint[] {
  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 `cattle_owid__owid_beef_production` 优先逻辑已废弃（OWID 表不再加载），
  // 直接进入国别 production fallback。

  // 回退到本国生产数据
  const sp = extractSlaughterProduction(countryId, tables)
  return sp.map(r => ({ date: r.date, value: r.production })).filter(r => r.value > 0)
}

// ── 10. extractDualLine ──

function extractDualLine(countryId: CountryId, tables: Record<string, any[]>): { name: string; data: PricePoint[] }[] {
  const sp = extractSlaughterProduction(countryId, tables)
  const inv = extractInventory(countryId, tables)

  const result: { name: string; data: PricePoint[] }[] = []

  const slaughterData = sp.map(r => ({ date: r.date, value: r.slaughter })).filter(r => r.value > 0)
  if (slaughterData.length) result.push({ name: '屠宰量', data: slaughterData })

  const prodData = sp.map(r => ({ date: r.date, value: r.production })).filter(r => r.value > 0)
  if (prodData.length) result.push({ name: '产量', data: prodData })

  const invData = inv.map(r => ({ date: r.date, value: r.inventory })).filter(r => r.value > 0)
  if (invData.length) result.push({ name: '存栏量', data: invData })

  return result.slice(0, 3)
}

// ── 11. extractTradeFlow ──

function extractTradeFlow(countryId: CountryId, tables: Record<string, any[]>): TradeFlowItem[] {
  const comtrade = tbl(tables, 'cattle_comtrade__comtrade_trade')
  if (!comtrade.length) return []

  const byYear: Record<number, { exportValue: number; importValue: number; exportVolume: number; importVolume: number }> = {}

  for (const r of comtrade) {
    const year = num(r.year)
    if (!byYear[year]) byYear[year] = { exportValue: 0, importValue: 0, exportVolume: 0, importVolume: 0 }
    if (r.flow === 'X') {
      byYear[year].exportValue += num(r.value_usd)
      byYear[year].exportVolume += num(r.qty_kg)
    } else if (r.flow === 'M') {
      byYear[year].importValue += num(r.value_usd)
      byYear[year].importVolume += num(r.qty_kg)
    }
  }

  return Object.entries(byYear)
    .map(([year, v]) => ({ date: normDate(year), ...v }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

// ── 12. extractTradePartners ──

function extractTradePartners(countryId: CountryId, tables: Record<string, any[]>): TradePartnerItem[] {
  // 优先用本国贸易伙伴表
  switch (countryId) {
    case 'argentina': {
      const t = tbl(tables, 'senasa_carne_pais')
      return t.filter(r => r.rubro && r.total_ton)
        .map(r => ({ name: r.rubro, value: num(r.total_ton) }))
        .sort((a, b) => b.value - a.value)
        .slice(0, 15)
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_exportacion_destino')
      const byCountry: Record<string, number> = {}
      for (const r of t) {
        const c = r.pais || 'Unknown'
        byCountry[c] = (byCountry[c] || 0) + num(r.value)
      }
      return Object.entries(byCountry)
        .map(([name, value]) => ({ name, value }))
        .sort((a, b) => b.value - a.value)
        .slice(0, 15)
    }
    case 'australia': {
      const t = tbl(tables, 'mla_report1_exports')
      const byCountry: Record<string, number> = {}
      for (const r of t) {
        const c = r.country_desc || 'Unknown'
        byCountry[c] = (byCountry[c] || 0) + num(r.weight_amt)
      }
      return Object.entries(byCountry)
        .map(([name, value]) => ({ name, value }))
        .sort((a, b) => b.value - a.value)
        .slice(0, 15)
    }
  }

  // 回退到 comtrade（按 hs_name 分组）
  const comtrade = tbl(tables, 'cattle_comtrade__comtrade_trade').filter(r => r.flow === 'X')
  const byProduct: Record<string, number> = {}
  for (const r of comtrade) {
    const p = r.hs_name || 'Unknown'
    byProduct[p] = (byProduct[p] || 0) + num(r.value_usd)
  }
  return Object.entries(byProduct)
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 15)
}

// ── 13. extractNetTrade ──

function extractNetTrade(countryId: CountryId, tables: Record<string, any[]>): NetTradeItem[] {
  const flow = extractTradeFlow(countryId, tables)
  return flow.map(r => ({
    date: r.date,
    netExport: r.exportValue - r.importValue,
  }))
}

// ═══════════════════════════════════════════════════════════════════════════
// 气候数据聚合
// ═══════════════════════════════════════════════════════════════════════════

/** 气候数据的元数据 */
export const CLIMATE_META = {
  temperature: { frequency: '年度', source: 'NASA GISTEMP', unit: '℃' } as ChartMeta,
  enso: { frequency: '季度', source: 'NOAA', unit: '℃' } as ChartMeta,
  soi: { frequency: '月度', source: 'NOAA', unit: '指数' } as ChartMeta,
}

/**
 * 加载气候数据（从 cattle_climate 源）
 * 提取温度异常、ENSO 指数、SOI 指数三条时间线
 */
export async function aggregateClimateData(): Promise<import('@/types/cattle-global').ClimateData> {
  try {
    const tables = await getSourceTables('climate')
    const result: Record<string, any[]> = {}

    for (const table of tables) {
      if (table.startsWith('_meta') || table === 'fetch_state' || table === 'sqlite_sequence') continue
      try {
        const { columns, rows } = await fetchAllPages('climate', table)
        result[table] = rowsToRecords(columns, rows)
      } catch {
        result[table] = []
      }
    }

    // NASA GISTEMP → 温度异常（年度）
    const temperature: PricePoint[] = []
    const gistemp = tbl(result, 'nasa_gistemp')
    for (const r of gistemp) {
      if (r.annual_jd != null) {
        temperature.push({ date: normDate(String(r.year)), value: num(r.annual_jd) })
      }
    }

    // ONI → ENSO 海表温度异常（按季节→日期）
    const enso: PricePoint[] = []
    const oni = tbl(result, 'oni')
    const seasonToMonth: Record<string, number> = { DJF: 12, MAM: 3, JJA: 6, SON: 9 }
    for (const r of oni) {
      const month = seasonToMonth[r.season]
      if (month && r.anom != null) {
        const year = r.season === 'DJF' ? r.year - 1 : r.year  // DJF 跨年
        enso.push({ date: normDate(`${year}-${String(month).padStart(2, '0')}`), value: num(r.anom) })
      }
    }

    // SOI → 南方涛动指数（月度）
    const precipitation: PricePoint[] = []
    const soi = tbl(result, 'soi')
    for (const r of soi) {
      if (r.soi != null) {
        precipitation.push({ date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`), value: num(r.soi) })
      }
    }

    return {
      temperature: sortByDate(temperature),
      precipitation: sortByDate(precipitation),
      enso: sortByDate(enso),
    }
  } catch {
    return { temperature: [], precipitation: [], enso: [] }
  }
}

// ═══════════════════════════════════════════════════════════════════════════
// 全球总览数据聚合
// ═══════════════════════════════════════════════════════════════════════════

/** 全球总览数据：各国牛肉产量 + 存栏量对比 */
export interface GlobalOverviewData {
  /** 各国最新牛肉产量（吨） */
  beefProduction: { country: string; value: number }[]
  /** 各国最新牛存栏量（头） */
  cattleStocks: { country: string; value: number }[]
  /** 全球年度牛肉产量趋势 */
  globalBeefTrend: PricePoint[]
}

/** 全球总览图表的元数据 */
export const GLOBAL_META = {
  beefProduction: { frequency: '年度', source: 'OWID', unit: '吨' } as ChartMeta,
  cattleStocks: { frequency: '年度', source: 'OWID', unit: '头' } as ChartMeta,
  globalBeefTrend: { frequency: '年度', source: 'OWID', unit: '吨' } as ChartMeta,
}

/**
 * 加载全球总览数据。
 *
 * OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
 * 原 OWID 全球数据源（cattle_owid.db）已删除，相关聚合逻辑（OWID_COUNTRIES、
 * OWID_LABELS、200+ 行业务代码）一并清理。函数保留签名（调用方在
 * `cattle-global/index.vue` 的 `v-else-if="globalData"` 已处理空数据情况），
 * 直接返回空数据，前端"全球总览"Tab 显示空状态。
 */
export async function aggregateGlobalData(): Promise<GlobalOverviewData> {
  return { beefProduction: [], cattleStocks: [], globalBeefTrend: [] }
}

// ═══════════════════════════════════════════════════════════════════════════
// 巴西专属聚合（BrazilDashboard 用）
// ═══════════════════════════════════════════════════════════════════════════

/** 取 IPEA 月度表数据（refdate, value）→ PricePoint[]，按日期升序 */
function ipeaMonthlySeries(tables: Record<string, any[]>, name: string): PricePoint[] {
  const t = tbl(tables, name)
  if (!t || !t.length) return []
  const out: PricePoint[] = []
  for (const r of t) {
    if (r.value == null) continue
    const d = String(r.refdate || '').slice(0, 10)
    if (!d) continue
    out.push({ date: d, value: num(r.value) })
  }
  return sortByDate(out)
}

/** 取 IPEA 月度表按品类拆分为多条 PriceSeries（共用 x 轴） */
function ipeaCategorySeries(tables: Record<string, any[]>, prefix: string, suffixMap: Record<string, string>): PriceSeries[] {
  const series: PriceSeries[] = []
  for (const [suffix, name] of Object.entries(suffixMap)) {
    const t = ipeaMonthlySeries(tables, `${prefix}${suffix}`)
    if (t.length > 0) series.push({ name, data: t, unit: '', frequency: '日度', source: 'IPEA' })
  }
  return series
}

/** 解析 "1º trimestre 2024" → 2024-Q1 → 2024-01-01（季度首日） */
function parsePtQuarter(s: string): string {
  if (!s) return ''
  const m = String(s).match(/(\d+)[ºo°]?\s*trimestre\s*(\d{4})/i)
  if (!m) return String(s).slice(0, 10)
  const q = parseInt(m[1], 10)
  const y = m[2]
  const month = (q - 1) * 3 + 1
  return normDate(`${y}-${String(month).padStart(2, '0')}`)
}

/** 解析 "1º trimestre 1997" → 季度末（用于按年排序时的截止） */
function parsePtQuarterEnd(s: string): string {
  if (!s) return ''
  const m = String(s).match(/(\d+)[ºo°]?\s*trimestre\s*(\d{4})/i)
  if (!m) return ''
  const q = parseInt(m[1], 10)
  const y = m[2]
  const month = q * 3
  return normDate(`${y}-${String(month).padStart(2, '0')}-28`)
}

/** 从 IBGE slaughter_state 行构建"按州按品类"序列 */
function buildStateSlaughterSeries(
  raw: any[],
  variavel: string,
  share: boolean
): PriceSeries[] {
  // 过滤目标 variavel + tipo_rebanho='Total'
  const filtered = raw.filter(r => r.variavel === variavel && r.tipo_rebanho === 'Total')
  if (!filtered.length) return []
  // 按 (uf, trimestre) 聚合
  const byUf = new Map<string, Map<string, number>>()
  for (const r of filtered) {
    const uf = r.uf || 'Unknown'
    const tri = parsePtQuarter(r.trimestre)
    if (!uf || !tri) continue
    if (!byUf.has(uf)) byUf.set(uf, new Map())
    const m = byUf.get(uf)!
    m.set(tri, (m.get(tri) || 0) + num(r.valor))
  }
  // 转 PriceSeries
  const series: PriceSeries[] = []
  for (const [uf, m] of byUf) {
    const data: PricePoint[] = []
    for (const [date, value] of m) data.push({ date, value })
    if (data.length) {
      series.push({
        name: uf,
        data: sortByDate(data),
        unit: share ? '%' : '',
        frequency: '季度',
        source: 'IBGE',
      })
    }
  }
  return series
}

/** 计算占比（每期总和归一化） */
function toShareSeries(series: PriceSeries[]): PriceSeries[] {
  if (!series.length) return []
  // 收集所有日期
  const dateMap = new Map<string, Map<string, number>>()
  for (const s of series) {
    for (const p of s.data) {
      if (!dateMap.has(p.date)) dateMap.set(p.date, new Map())
      dateMap.get(p.date)!.set(s.name, p.value)
    }
  }
  return series.map(s => {
    const data = s.data.map(p => {
      const total = Array.from(dateMap.get(p.date)?.values() || []).reduce((a, b) => a + b, 0)
      return { date: p.date, value: total > 0 ? (p.value / total) * 100 : 0 }
    })
    return { ...s, data, unit: '%' }
  })
}

/** 按半年/年度重采样（叠加） */
function resampleStack(series: PriceSeries[], mode: 'half' | 'year'): PriceSeries[] {
  if (!series.length) return []
  return series.map(s => {
    const bucket = new Map<string, number>()
    for (const p of s.data) {
      const y = p.date.slice(0, 4)
      const m = parseInt(p.date.slice(5, 7), 10)
      let key: string
      if (mode === 'half') {
        const half = m <= 6 ? 'H1' : 'H2'
        key = `${y}-${half}-01`
      } else {
        key = `${y}-01-01`
      }
      if (mode === 'half') {
        // 半年叠加：H1 取该州上半年 3 季度值之和（粗略近似）
        bucket.set(key, (bucket.get(key) || 0) + p.value)
      } else {
        // 年度：4 季度累加
        bucket.set(key, (bucket.get(key) || 0) + p.value)
      }
    }
    const data = Array.from(bucket.entries()).map(([date, value]) => ({ date, value }))
    return { ...s, data: sortByDate(data) }
  })
}

/** B3 期货：按合约代码分组 OHLC + 成交量 */
function buildB3ContractGroups(rows: any[]): { groups: B3ContractGroup[]; all: B3ContractGroup[] } {
  if (!rows.length) return { groups: [], all: [] }
  // 按 symbol 分组
  const bySymbol = new Map<string, any[]>()
  for (const r of rows) {
    const sym = r.symbol
    if (!sym) continue
    if (!bySymbol.has(sym)) bySymbol.set(sym, [])
    bySymbol.get(sym)!.push(r)
  }
  const monthNames = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
  const groups: B3ContractGroup[] = []
  for (const [sym, rs] of bySymbol) {
    if (!sym.startsWith('BGI')) continue
    const monthChar = sym.charAt(3)
    const year2 = parseInt(sym.slice(4), 10)
    const monthIdx = monthNames.indexOf(monthChar)
    if (monthIdx < 0) continue
    const year = 2000 + year2
    const label = `${monthIdx + 1}月${year}`
    const ohlc: OHLCPoint[] = []
    const volume: PricePoint[] = []
    const contractPoints: { date: string; symbol: string }[] = []
    const sorted = [...rs].sort((a, b) => String(a.refdate).localeCompare(String(b.refdate)))
    for (const r of sorted) {
      const date = String(r.refdate).slice(0, 10)
      if (r.open != null && r.high != null && r.low != null && r.close != null) {
        ohlc.push({ date, open: num(r.open), high: num(r.high), low: num(r.low), close: num(r.close) })
      }
      if (r.volume != null) volume.push({ date, value: num(r.volume) })
      contractPoints.push({ date, symbol: sym })
    }
    groups.push({ monthCode: sym, label, ohlc, volume, contractPoints })
  }
  // 按合约代码排序（BGI 字母序）
  groups.sort((a, b) => a.monthCode.localeCompare(b.monthCode))
  return { groups, all: groups }
}

/**
 * 加载巴西 Dashboard 所需的全部数据
 *
 * 数据来源：
 *   - 本国 DB（cattle_brazil）：cepea_precos / b3_bgi_futures / ipea_* / ibge_slaughter_*
 *   - 跨国 DB（cattle_fao / cattle_comtrade）
 */
export async function aggregateBrazilData(): Promise<BrazilAggregatedData> {
  const warnings: string[] = []

  // ── 1. 拉取巴西本国全部表 ──
  const { data: brTables, warnings: brWarnings } = await fetchCountryTables('brazil')
  warnings.push(...brWarnings)

  // ── 2. 拉取跨国源（FAO + Comtrade）──
  const { data: crossData, errors: crossErrors } = await fetchCrossSourceData('brazil')
  warnings.push(...crossErrors)
  const allTables: Record<string, any[]> = { ...brTables, ...crossData }

  // ── 3. FAO Brazil 牛肉价格（USD/tonne + PPI）──
  // 接受的 item 列表：主项 + (biological) 子项 + Raw milk of cattle
  // (biological) 是 FAO 的子分类扩展，覆盖更晚的年份（2011-2016）；
  // Raw milk of cattle 反映奶业价格，可作为辅助参考线。
  const FAO_USD_ITEMS = [
    'Meat of cattle with the bone, fresh or chilled',
    'Meat of cattle with the bone, fresh or chilled (biological)',
    'Raw milk of cattle',
  ] as const
  const faoRaw = tbl(allTables, 'cattle_fao__fao_prices') || []
  const faoBrazilBeef = faoRaw.filter(r =>
    r.area === 'Brazil' && FAO_USD_ITEMS.includes(r.item as typeof FAO_USD_ITEMS[number])
  )
  const faoPriceUsd: PriceSeries[] = []
  const faoPricePpi: PriceSeries[] = []
  // 按 item 拆分（一个 item 一条 series）
  const usdByItem = new Map<string, { date: string; value: number }[]>()
  const ppiByItem = new Map<string, { date: string; value: number }[]>()
  for (const r of faoBrazilBeef) {
    const y = String(r.year || '')
    if (!y) continue
    const date = normDate(y)
    const v = num(r.value)
    if (r.element === 'Producer Price (USD/tonne)') {
      if (!usdByItem.has(r.item)) usdByItem.set(r.item, [])
      usdByItem.get(r.item)!.push({ date, value: v })
    } else if (r.element === 'Producer Price Index (2014-2016 = 100)') {
      if (!ppiByItem.has(r.item)) ppiByItem.set(r.item, [])
      ppiByItem.get(r.item)!.push({ date, value: v })
    }
  }
  // 系列名称：去掉公共后缀，使图例更清晰
  const itemDisplayName = (item: string): string => {
    if (item === 'Meat of cattle with the bone, fresh or chilled') return '牛肉 (主项)'
    if (item === 'Meat of cattle with the bone, fresh or chilled (biological)') return '牛肉 (biological)'
    if (item === 'Raw milk of cattle') return '生鲜牛奶'
    return item
  }
  // USD/tonne 多条 series
  for (const [item, data] of usdByItem) {
    if (data.length > 1) faoPriceUsd.push({
      name: itemDisplayName(item),
      data: sortByDate(data),
      unit: 'USD/tonne',
      frequency: '年度',
      source: 'FAO',
    })
  }
  // PPI 多条 series
  for (const [item, data] of ppiByItem) {
    if (data.length > 1) faoPricePpi.push({
      name: itemDisplayName(item),
      data: sortByDate(data),
      unit: 'PPI (2014-2016=100)',
      frequency: '年度',
      source: 'FAO',
    })
  }

  // ── 4. Comtrade 巴西进出口（按品类）──
  // 使用 reporter_code=76 过滤巴西（更可靠：不受 reporter_name 翻译影响）
  const ctRaw = tbl(allTables, 'cattle_comtrade__comtrade_trade') || []
  const ctBrazil = ctRaw.filter(r => Number(r.reporter_code) === 76)
  // 按 (year, hs_name) 聚合
  const ctByCatYear = new Map<string, { date: string; categories: Record<string, number> }>()
  for (const r of ctBrazil) {
    const y = num(r.year)
    const cat = r.hs_name || '其他'
    const key = String(y)
    if (!ctByCatYear.has(key)) ctByCatYear.set(key, { date: normDate(key), categories: {} })
    const flow = r.flow === 'X' ? 'export' : r.flow === 'M' ? 'import' : 'other'
    const ck = `${cat} (${flow})`
    ctByCatYear.get(key)!.categories[ck] = (ctByCatYear.get(key)!.categories[ck] || 0) + num(r.value_usd)
  }
  // 转 PriceSeries（多类别）
  const ctByCategory = new Map<string, { date: string; value: number }[]>()
  for (const entry of ctByCatYear.values()) {
    for (const [cat, val] of Object.entries(entry.categories)) {
      if (!ctByCategory.has(cat)) ctByCategory.set(cat, [])
      ctByCategory.get(cat)!.push({ date: entry.date, value: val })
    }
  }
  const comtradeBeefExport: PriceSeries[] = []
  const comtradeBeefImport: PriceSeries[] = []
  for (const [cat, data] of ctByCategory) {
    if (data.length < 2) continue
    const series: PriceSeries = { name: cat, data: sortByDate(data), unit: 'USD', frequency: '年度', source: 'UN Comtrade' }
    if (cat.includes('export')) comtradeBeefExport.push(series)
    else if (cat.includes('import')) comtradeBeefImport.push(series)
  }
  // 净出口
  const comtradeBeefNetTrade: PriceSeries[] = []
  const netByDate = new Map<string, { exp: number; imp: number }>()
  for (const r of ctBrazil) {
    const y = num(r.year)
    if (!netByDate.has(String(y))) netByDate.set(String(y), { exp: 0, imp: 0 })
    const slot = netByDate.get(String(y))!
    if (r.flow === 'X') slot.exp += num(r.value_usd)
    else if (r.flow === 'M') slot.imp += num(r.value_usd)
  }
  const netData: PricePoint[] = []
  for (const [y, v] of netByDate) netData.push({ date: normDate(y), value: v.exp - v.imp })
  if (netData.length) comtradeBeefNetTrade.push({ name: '净出口', data: sortByDate(netData), unit: 'USD', frequency: '年度', source: 'UN Comtrade' })

  // ── 5. IBGE slaughter_state ──
  const ibgeStateRaw = tbl(allTables, 'ibge_slaughter_state') || []
  // 全国 slaughter state 数据
  const stateSlaughterQuantity = buildStateSlaughterSeries(ibgeStateRaw, 'Animais abatidos', false)
  const stateSlaughterQuantityShare = toShareSeries(stateSlaughterQuantity)
  const stateSlaughterWeight = buildStateSlaughterSeries(ibgeStateRaw, 'Peso total das carcaças', false)
  const stateSlaughterWeightShare = toShareSeries(stateSlaughterWeight)
  const stateSlaughterUnits = buildStateSlaughterSeries(ibgeStateRaw, 'Número de informantes', false)
  const stateSlaughterUnitsShare = toShareSeries(stateSlaughterUnits)
  // 半年/年度重采样
  const stateSlaughterQuantityHalfYear = resampleStack(stateSlaughterQuantity, 'half')
  const stateSlaughterQuantityHalfYearShare = toShareSeries(stateSlaughterQuantityHalfYear)
  const stateSlaughterQuantityYear = resampleStack(stateSlaughterQuantity, 'year')
  const stateSlaughterQuantityYearShare = toShareSeries(stateSlaughterQuantityYear)
  const stateSlaughterWeightHalfYear = resampleStack(stateSlaughterWeight, 'half')
  const stateSlaughterWeightHalfYearShare = toShareSeries(stateSlaughterWeightHalfYear)
  const stateSlaughterWeightYear = resampleStack(stateSlaughterWeight, 'year')
  const stateSlaughterWeightYearShare = toShareSeries(stateSlaughterWeightYear)
  const stateSlaughterUnitsHalfYear = resampleStack(stateSlaughterUnits, 'half')
  const stateSlaughterUnitsHalfYearShare = toShareSeries(stateSlaughterUnitsHalfYear)
  const stateSlaughterUnitsYear = resampleStack(stateSlaughterUnits, 'year')
  const stateSlaughterUnitsYearShare = toShareSeries(stateSlaughterUnitsYear)

  // ── 6. IPEA 分品类屠宰量 + 重量（4 类）──
  const quantitySuffixes: Record<string, string> = {
    abqubo12: '阉牛（Bois）', abqubv12: '公牛（Novilhos）',
    abquva12: '母牛（Vacas）', abquno12: '母犊（Novilhas）',
  }
  const weightSuffixes: Record<string, string> = {
    abpebo12: '阉牛（Bois）', abpebv12: '公牛（Novilhos）',
    abpeva12: '母牛（Vacas）', abpeno12: '母犊（Novilhas）',
  }
  const categoryQuantity = ipeaCategorySeries(allTables, 'ipea_abate12_', quantitySuffixes)
  const categoryWeight = ipeaCategorySeries(allTables, 'ipea_abate12_', weightSuffixes)
  // 各品类屠宰均重 = 重量(千吨) / 数量(千头) * 1000 = kg/头
  const categoryAvgWeight: PriceSeries[] = []
  for (const qs of categoryQuantity) {
    const ws = categoryWeight.find(w => w.name === qs.name)
    if (!ws) continue
    const qMap = new Map(qs.data.map(p => [p.date, p.value]))
    const avgData: PricePoint[] = []
    for (const wp of ws.data) {
      const qv = qMap.get(wp.date)
      if (qv && qv > 0) avgData.push({ date: wp.date, value: (wp.value * 1000) / (qv * 1000) })
    }
    if (avgData.length) categoryAvgWeight.push({ name: qs.name, data: sortByDate(avgData), unit: 'kg/头', frequency: '日度', source: 'IPEA' })
  }

  // ── 7. CEPEA / IPEA 双轴数据 ──
  const cepeaRaw = tbl(allTables, 'cepea_precos') || []
  // Boi Gordo CEPEA/ESALQ 的 BRL/arroba + USD/arroba
  const cepeaBoi = cepeaRaw.filter(r => r.indicador === 'Boi Gordo CEPEA/ESALQ')
  const cepeaBrlData: PricePoint[] = []
  const cepeaUsdData: PricePoint[] = []
  for (const r of cepeaBoi) {
    const d = normDate(r.data)
    if (!d) continue
    if (r.brl_arroba != null) cepeaBrlData.push({ date: d, value: num(r.brl_arroba) })
    if (r.usd_arroba != null) cepeaUsdData.push({ date: d, value: num(r.usd_arroba) })
  }
  // IPEA 牛肉批发价指数（月度）
  const ipeaBeef = ipeaMonthlySeries(allTables, 'ipea_ifs12_beefb12')
  const cepeaIpeaDual = {
    cepea: sortByDate(cepeaBrlData),
    ipea: ipeaBeef,
  }

  // CEPEA 多价格（BRL/USD）按 indicador 分组
  const cepeaMultiPriceBrl: PriceSeries[] = []
  const cepeaMultiPriceUsd: PriceSeries[] = []
  const cepeaBezerroPeso: PricePoint[] = []
  const brlByInd = new Map<string, PricePoint[]>()
  const usdByInd = new Map<string, PricePoint[]>()
  for (const r of cepeaRaw) {
    const ind = r.indicador || 'Unknown'
    const d = normDate(r.data)
    if (!d) continue
    if (r.brl_arroba != null) {
      if (!brlByInd.has(ind)) brlByInd.set(ind, [])
      brlByInd.get(ind)!.push({ date: d, value: num(r.brl_arroba) })
    }
    if (r.usd_arroba != null) {
      if (!usdByInd.has(ind)) usdByInd.set(ind, [])
      usdByInd.get(ind)!.push({ date: d, value: num(r.usd_arroba) })
    }
    if (ind === 'Bezerro MS Peso' && r.peso_kg != null) {
      cepeaBezerroPeso.push({ date: d, value: num(r.peso_kg) })
    }
  }
  for (const [name, data] of brlByInd) {
    if (data.length > 30) cepeaMultiPriceBrl.push({ name, data: sortByDate(data), unit: 'BRL/arroba', frequency: '日度', source: 'CEPEA' })
  }
  for (const [name, data] of usdByInd) {
    if (data.length > 30) cepeaMultiPriceUsd.push({ name, data: sortByDate(data), unit: 'USD/arroba', frequency: '日度', source: 'CEPEA' })
  }

  // ── 8. IPEA 牛肉/活牛价比 ──
  const ratioData = ipeaMonthlySeries(allTables, 'ipea_deral12_prbgo12')
  const beefCattleRatio: PriceSeries[] = ratioData.length
    ? [{ name: 'IPEA 牛肉/活牛价比（PR 州）', data: ratioData, unit: '指数', frequency: '日度', source: 'IPEA / DERAL' }]
    : []

  // ── 9. B3 期货 ──
  const b3Raw = tbl(allTables, 'b3_bgi_futures') || []
  const { groups: b3ContractGroups } = buildB3ContractGroups(b3Raw)
  // 旧主力合约（取第一个合约）
  const b3Futures: OHLCPoint[] = b3ContractGroups[0]?.ohlc || []

  return {
    warnings,
    faoPriceUsd,
    faoPricePpi,
    comtradeBeefExport,
    comtradeBeefImport,
    comtradeBeefNetTrade,
    stateSlaughterQuantity,
    stateSlaughterQuantityShare,
    stateSlaughterQuantityHalfYear,
    stateSlaughterQuantityHalfYearShare,
    stateSlaughterQuantityYear,
    stateSlaughterQuantityYearShare,
    stateSlaughterWeight,
    stateSlaughterWeightShare,
    stateSlaughterWeightHalfYear,
    stateSlaughterWeightHalfYearShare,
    stateSlaughterWeightYear,
    stateSlaughterWeightYearShare,
    stateSlaughterUnits,
    stateSlaughterUnitsShare,
    stateSlaughterUnitsHalfYear,
    stateSlaughterUnitsHalfYearShare,
    stateSlaughterUnitsYear,
    stateSlaughterUnitsYearShare,
    categoryQuantity,
    categoryWeight,
    categoryAvgWeight,
    cepeaIpeaDual,
    cepeaMultiPriceBrl,
    cepeaMultiPriceUsd,
    cepeaBezerroPeso: sortByDate(cepeaBezerroPeso),
    beefCattleRatio,
    b3Futures,
    b3ContractGroups,
    b3AvailableMonths: b3ContractGroups,
  }
}
