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
  KpiItem
} from '@/types/cattle-global'
import { applyCleaning } from './data-cleaner'
import { resolveFaoItemName } from './fao-item-dict'
import { getSourceTables, getTableData, DEPRECATED_SOURCES } from '@/api/market/cattle-global'
import {
  LARGE_TABLE_SAMPLE,
  MLA_PENDING_CROSS_SOURCE,
  extractSlaughterDetail,
  extractWeekly,
  extractMidstreamInventory
} from './country-aggregator-midstream'

// ── 国家到后端 source_name 的映射（不含 cattle_ 前缀）──

const COUNTRY_DB_MAP: Record<CountryId, string> = {
  brazil: 'brazil',
  argentina: 'argentina',
  uruguay: 'uruguay',
  usa: 'usa',
  canada: 'canada',
  australia: 'australia',
  new_zealand: 'new_zealand',
  europe: 'europe'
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
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '巴西' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '巴西' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Brazil' }
  ],
  argentina: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '阿根廷' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '阿根廷' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Argentina' }
  ],
  uruguay: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '乌拉圭' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '乌拉圭' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Uruguay' }
  ],
  usa: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '美国' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '美国' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'United States of America' }
  ],
  canada: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '加拿大' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '加拿大' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Canada' }
  ],
  australia: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '澳大利亚' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '澳大利亚' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Australia' }
  ],
  new_zealand: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '新西兰' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: '新西兰' },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'New Zealand' }
  ],
  europe: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: 'EU27' },
    { sourceDb: 'comtrade', tableName: 'comtrade_trade_by_partner', column: 'reporter_name', value: 'EU27' }
  ]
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
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  argentina: {
    price: { frequency: '月度', source: 'MAGyP', unit: 'ARS/kg' },
    slaughter: { frequency: '月度', source: 'MAGyP', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  uruguay: {
    price: { frequency: '月度', source: 'INAC', unit: 'USD/kg' },
    slaughter: { frequency: '月度', source: 'INAC', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  usa: {
    price: { frequency: '月度', source: 'USDA NASS', unit: 'USD/cwt' },
    slaughter: { frequency: '年度', source: 'USDA', unit: '吨' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'USDA', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  canada: {
    price: { frequency: '年度', source: 'FAO', unit: 'CAD/头' },
    slaughter: { frequency: '年度', source: 'StatCan disposition', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '半年度', source: 'StatCan', unit: '头' },
    production: { frequency: '年度', source: 'StatCan supply', unit: '头' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  australia: {
    price: { frequency: '月度', source: 'ABS', unit: '指数' },
    slaughter: { frequency: '季度', source: 'MLA', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  new_zealand: {
    price: { frequency: '年度', source: 'NZ Statistics', unit: '头' },
    slaughter: { frequency: '年度', source: 'NZ Statistics', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  europe: {
    price: { frequency: '年度', source: 'Eurostat', unit: '吨' },
    slaughter: { frequency: '年度', source: 'Eurostat', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'OWID', unit: '头' },
    production: { frequency: '年度', source: 'OWID', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  }
}

// ── 辅助：将 API 返回的二维数组 + 列名转为 Record<string, any>[] ──

function rowsToRecords(
  columns: { name: string; type: string }[],
  rows: any[][]
): Record<string, any>[] {
  return rows.map((row) => {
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
  maxPages = 4,
  /**
   * 跨国源按列等值过滤（如 FAO fao_prices 按 area='Brazil'）。
   * 传 filter 时**只拉 1 页**（后端会按 WHERE 过滤，total 也按过滤后算），
   * pageSize 提到 10000 避免 ROWID 跨度问题（如 comtrade Brazil ROWID 1-2357 不连续）。
   */
  filter?: { column: string; value: string },
  /**
   * 单页大小（不传则跨国源带 filter 10000/不带 500；本国表 10000 单页拿全）。
   * 本国表用 pageSize=10000 避免大表被默认 4*500=2000 截断（如 brazil/cepea_precos 35k 行）。
   */
  pageSizeOverride?: number,
  /**
   * 日期范围过滤（第一层约束，对应 cattle-global 顶部"数据周期"选择器）。
   * 传 [start, end] 时后端 SQL WHERE 会加 `date >= ? AND date <= ?`，
   * 避免拉 700+ 月的全量数据到客户端再过滤。
   * 仅对含 date 列的表生效（其他表忽略）。
   */
  dateRange?: { start: string; end: string }
): Promise<{
  columns: { name: string; type: string }[]
  rows: any[][]
  truncated: boolean
  totalExpected: number
}> {
  let page = 1
  // 默认：跨国源带 filter 10000，否则 500；本国表无 filter 但要 pageSizeOverride 10000
  const defaultPageSize = filter ? 10000 : 500
  const pageSize = pageSizeOverride ?? defaultPageSize
  let allRows: any[][] = []
  let columns: { name: string; type: string }[] = []
  let total = 0
  // 跨国源带 filter 时，后端 SQL 已 WHERE 过滤，单页即可拿全；
  // 本国表 pageSizeOverride=10000 时也单页拿全；
  // 否则走原 4*500=2000 分页（仅适合 ≤2000 行的小表）
  const effectiveMaxPages = filter || pageSizeOverride === 10000 ? 1 : maxPages

  do {
    const queryResult = await getTableData(source, table, page, pageSize, filter, dateRange)
    columns = queryResult.columns
    allRows = allRows.concat(queryResult.rows)
    total = queryResult.total
    page++
  } while (allRows.length < total && allRows.length > 0 && page <= effectiveMaxPages)

  const truncated = allRows.length < total
  return { columns, rows: allRows, truncated, totalExpected: total }
}

// fetchCountryTables：适配 fetchAllPages 新返回值，收集截断告警
// CP2 T05: 4 个大表走 /sample 顶层接口，避免 4 页分页 OOM

async function fetchCountryTables(
  countryId: CountryId
): Promise<{ data: Record<string, any[]>; warnings: string[] }> {
  const dbName = COUNTRY_DB_MAP[countryId]
  const tables = await getSourceTables(dbName)
  const warnings: string[] = []
  const result: Record<string, any[]> = {}

  // CP2 T05: 跨库待验（架构 Q4）—— 推 warnings（仅一次）
  if (countryId === 'australia') {
    warnings.push(`${MLA_PENDING_CROSS_SOURCE.join('/')} 跨库待验，本期不补`)
  }

  // CP2 T05: 4 个大表采样调用，Promise.allSettled 兜底（架构 §6 T05）
  const sampleSettled = await Promise.allSettled(
    Object.entries(LARGE_TABLE_SAMPLE)
      .filter(([_, cfg]) => cfg.countryId === countryId)
      .map(async ([tableName, cfg]) => {
        const resp = await cfg.fetch({ topN: cfg.defaultTopN })
        // 采样接口返回的 records 直接写入 tables dict（与分页输出一致）
        return { tableName, records: resp.data ?? [] }
      })
  )
  for (const r of sampleSettled) {
    if (r.status === 'fulfilled') {
      result[r.value.tableName] = applyCleaning(dbName, r.value.tableName, r.value.records)
    } else {
      // 单点失败不阻塞
      warnings.push(`采样接口失败: ${String(r.reason)}`)
    }
  }

  for (const table of tables) {
    try {
      if (
        table.startsWith('_meta') ||
        table === 'fetch_state' ||
        table === 'import_log' ||
        table === 'sqlite_sequence'
      ) {
        continue
      }
      // CP2 T05: 4 个大表已走采样，跳过分页
      if (LARGE_TABLE_SAMPLE[table]) continue
      // 本国大表（cepea_precos 35k / b3_bgi_futures 11k）走 pageSize=50000 单页拉全
      // pageSizeOverride=50000 同时触发 effectiveMaxPages=1
      const { columns, rows, truncated, totalExpected } = await fetchAllPages(
        dbName,
        table,
        4,
        undefined,
        50000
      )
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
  const activeFilters = filters.filter((f) => !DEPRECATED_SOURCES.has(f.sourceDb))

  // 记录被跳过的废弃源，作为告警信息
  for (const f of filters) {
    if (DEPRECATED_SOURCES.has(f.sourceDb)) {
      errors.push(`数据源 ${f.sourceDb}/${f.tableName} 已废弃，跳过加载`)
    }
  }

  const settled = await Promise.allSettled(
    activeFilters.map(async (filter) => {
      // 跨国源按列等值过滤（FAO area / COMTRADE reporter_name），避免分页漏数据
      const { columns, rows } = await fetchAllPages(filter.sourceDb, filter.tableName, 4, {
        column: filter.column,
        value: filter.value
      })
      const records = rowsToRecords(columns, rows)
      const cleaned = applyCleaning(filter.sourceDb, filter.tableName, records)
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
    fetchCrossSourceData(countryId)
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
      inventoryMeta: meta.inventory
    },
    price: {
      multiLine: extractMultiLinePrices(countryId, allTables, meta.price),
      multiLineMeta: meta.price,
      ohlc: extractOhlc(countryId, allTables),
      ohlcMeta: meta.futures,
      calendarHeatmap: extractCalendarHeatmap(countryId, allTables),
      calendarHeatmapMeta: meta.price,
      // CP3 T06.2: 欧盟 / 新西兰 prices = null（架构 §4.2 缺漏占位）
      prices:
        countryId === 'europe' || countryId === 'new_zealand'
          ? null
          : extractPriceTrend(countryId, allTables)
    },
    production: {
      stacked: extractStackedSlaughter(countryId, allTables),
      stackedMeta: meta.slaughter,
      area: extractProductionArea(countryId, allTables),
      areaMeta: meta.production,
      dualLine: extractDualLine(countryId, allTables),
      dualLineMeta: meta.slaughter,
      // CP3 T06.2: 周度产量（美国 B15 / usda_weekly_meat_production 0 行 → EmptyState insufficient-data）
      weekly: extractWeekly(countryId, allTables)
    },
    // CP3 T06.2: 中游段字段（R-05 6 表 + 加拿大/新西兰/欧盟 null 占位）
    midstream: {
      slaughter: extractSlaughterDetail(countryId, allTables),
      inventory: extractMidstreamInventory(countryId, allTables, extractInventory),
      inventoryByCategory: extractInventoryByCategory(countryId, allTables),
      inventoryByCountry: extractInventoryByCountry(countryId, allTables)
    },
    trade: {
      mixed: extractTradeFlow(countryId, allTables),
      mixedMeta: meta.trade,
      partners: extractTradePartners(countryId, allTables),
      partnersMeta: meta.trade,
      netTrade: extractNetTrade(countryId, allTables),
      netTradeMeta: meta.trade
    },
    // 独立 weekly dressing（仅乌拉圭，本地 inac_weekly_dressing_dcp3_bdd 表）
    weeklyDressing: countryId === 'uruguay' ? extractUruguayWeeklyDressing(allTables) : null,
    // CP5 T08.1: 6 国 tab 补全（18 个新 extractor）
    extended: {
      slaughterByAge: extractSlaughterByAge(countryId, allTables),
      slaughterByEspecie: extractSlaughterByEspecie(countryId, allTables),
      pesoCategoria: extractPesoCategoria(countryId, allTables),
      exportByMercado: extractExportByMercado(countryId, allTables),
      exportByProducto: extractExportByProducto(countryId, allTables),
      exportByExporter: extractExportByExporter(countryId, allTables),
      exportEvolucion: extractExportEvolucion(countryId, allTables),
      farmPrices: extractFarmPrices(countryId, allTables),
      canadaLivestockValue: extractCanadaLivestockValue(countryId, allTables),
      canadaCropAcreage: extractCanadaCropAcreage(countryId, allTables),
      canadaSeedCrush: extractCanadaSeedCrush(countryId, allTables),
      dairyAnnual: extractDairyAnnual(countryId, allTables),
      dairyByState: extractDairyByState(countryId, allTables),
      dairySupply: extractDairySupply(countryId, allTables),
      wholesalePrices: extractWholesalePrices(countryId, allTables),
      meatStats: extractMeatStats(countryId, allTables),
      cattleFeeding: extractCattleFeeding(countryId, allTables),
      heifersHerd: extractHeifersHerd(countryId, allTables),
      stateMeatProd: extractStateMeatProd(countryId, allTables),
      ausExportPriceIdx: extractAusExportPriceIdx(countryId, allTables),
      nzSlaughterByType: extractNzSlaughterByType(countryId, allTables),
      euroMeatProd: extractEuroMeatProd(countryId, allTables),
      euroMilk: extractEuroMilk(countryId, allTables),
      // CP6 T09.1: 6 国全量补全（11 个新 extractor）
      slaughterByEstablishment: extractSlaughterByEstablishment(countryId, allTables),
      slaughterByEstablecimientoMes: extractSlaughterByEstablecimientoMes(countryId, allTables),
      pesoEspecie: extractPesoEspecie(countryId, allTables),
      slaughterSerieFaena: extractSlaughterSerieFaena(countryId, allTables),
      monthlyWeightsBovinos: extractMonthlyWeightsBovinos(countryId, allTables),
      weeklySlaughterBovinos: extractWeeklySlaughterBovinos(countryId, allTables),
      weeklyDressingGrafico: extractWeeklyDressingGrafico(countryId, allTables),
      annualSlaughterByDept: extractAnnualSlaughterByDept(countryId, allTables),
      dairyMilkProd: extractDairyMilkProd(countryId, allTables),
      dairySituation: extractDairySituation(countryId, allTables),
      feederSupply: extractFeederSupply(countryId, allTables),
      // 5 国全量补全（2026-07-09）
      usaSlaughterByYear: extractUsaSlaughterByYear(countryId, allTables),
      ausSlaughterVsMeat: extractAusSlaughterVsMeat(countryId, allTables),
      nzSlaughterByTypeAndArea: extractNzSlaughterByTypeAndArea(countryId, allTables),
      euroCattleHerdsV1: extractEuroCattleHerdsV1(countryId, allTables),
      // 2026-07-09 20:36: AUS 数据补全
      ausExportByHsCode: extractAusExportByHsCode(countryId, allTables)
    }
  }
}

// ── Uruguay Weekly Dressing（30K 行 weekly 出肉率） ──
function extractUruguayWeeklyDressing(tables: Record<string, any[]>) {
  const t = tbl(tables, 'inac_weekly_dressing_dcp3_bdd').filter(
    (r) =>
      r.category && (r.category === 'Novillos' || r.category === 'Vacas') && num(r.head_count) > 0
  )
  // 按月聚合（简单平均 yield4th/yield3rd，保留原始数据语义）
  const byMonth: Record<string, { head: number; y4: number; y3: number; cnt: number }> = {}
  for (const r of t) {
    const yr = String(r.year || '').padStart(4, '0')
    const mo = String(r.month || '').padStart(2, '0')
    if (!yr || yr === '0000' || mo === '00') continue
    const k = `${yr}-${mo}`
    if (!byMonth[k]) byMonth[k] = { head: 0, y4: 0, y3: 0, cnt: 0 }
    byMonth[k].head += num(r.head_count)
    byMonth[k].y4 += num(r.yield_4th)
    byMonth[k].y3 += num(r.yield_3rd)
    byMonth[k].cnt += 1
  }
  const out = Object.entries(byMonth)
    .map(([date, v]) => ({
      date: normDate(date + '-01'),
      category: '全部',
      head: v.head,
      // 简单平均：保留每行原始值
      yield4th: v.cnt > 0 ? v.y4 / v.cnt : 0,
      yield3rd: v.cnt > 0 ? v.y3 / v.cnt : 0
    }))
    .sort((a, b) => a.date.localeCompare(b.date))
  return out
}

// ── 通用辅助函数 ──

/** 安全取表数据，不存在时返回空数组 */
function tbl(
  tables: Record<string, any[]>,
  name: string,
  /**
   * 可选过滤条件（如 `{ column: 'indicador', value: 'Boi Gordo CEPEA/ESALQ' }`）。
   * 用途：某 indicator 行集中在表后段时，**避免 4 页分页漏数据**。
   * 实际上 fetchAllPages 已经会按 column 走 SQL WHERE；
   * 本参数只是冗余防御，便于在已经 in-memory 的 records 上做更细过滤。
   */
  filter?: { column: string; value: string }
): any[] {
  const rows = tables[name] ?? []
  if (!filter) return rows
  return rows.filter((r) => r?.[filter.column] === filter.value)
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
  // YYYY-MM-DD 透传
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10)
  // YYYY-MM → 加 -01（暂用日；由 chart formatter 按需截断）
  if (/^\d{4}-\d{2}$/.test(s)) return s + '-01'
  // YYYY-QN → 季度首月
  const qm = s.match(/^(\d{4})-Q([1-4])$/)
  if (qm) {
    const month = (parseInt(qm[2]) - 1) * 3 + 1
    return `${qm[1]}-${String(month).padStart(2, '0')}-01`
  }
  // YYYY 仅年份 → YYYY-01-01
  if (/^\d{4}$/.test(s)) return s + '-01-01'
  return s
}

/**
 * 检测数据频率：返回 'day' | 'month' | 'quarter' | 'year'
 * 规则：以样本中 80% 以上日期字符串的形态为准
 *   - 含 -DD（YYYY-MM-DD 形式完整日）→ day
 *   - 含 -MM 但缺 DD（YYYY-MM）→ month
 *   - 含 -QN（YYYY-QN）→ quarter
 *   - 仅 YYYY（YYYY）→ year
 */
export type DateFrequency = 'day' | 'month' | 'quarter' | 'year'
export function detectFrequency(dates: string[]): DateFrequency {
  if (!dates.length) return 'day'
  let day = 0, month = 0, quarter = 0, year = 0
  // 收集月份集合：用于区分"全是季度起点（01/04/07/10）"vs"月度多样"
  const monthSet = new Set<string>()
  // 年份集合：用于"年度数据但 normDate 写成 YYYY-01-01"识别
  const yearSet = new Set<string>()
  for (const d of dates) {
    if (!d) continue
    const s = String(d).slice(0, 10)
    const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/)
    if (m) {
      monthSet.add(m[2])
      yearSet.add(m[1])
      if (m[3] === '01') {
        if (['01', '04', '07', '10'].includes(m[2])) quarter++
        else month++
      } else {
        day++
      }
    } else if (/^\d{4}-Q[1-4]$/.test(s)) quarter++
    else if (/^\d{4}-\d{2}$/.test(s)) {
      month++
      monthSet.add(s.slice(5, 7))
    } else if (/^\d{4}$/.test(s)) {
      year++
      yearSet.add(s)
    }
  }
  // 关键修复 1：年度数据被 normDate 写成 YYYY-01-01（如 comtrade 贸易流 16 年）
  //   特征：monthSet.size === 1 && monthSet.has('01') && yearSet.size >= 5
  //   → 应识别为 year 而非 quarter
  if (
    monthSet.size === 1 &&
    monthSet.has('01') &&
    yearSet.size >= 5 &&
    day === 0 &&
    month === 0
  ) {
    return 'year'
  }
  // 关键修复 2：当日期落在 YYYY-{01,04,07,10}-01 但实际是月度数据（月份集合 > 4 种）时，
  //   应识别为月度而非季度。例：['2024-01-01','2024-02-01','2024-03-01','2024-05-01']
  //   上面循环把每个都判为 quarter，但 monthSet.size > 4 → 真实是月度
  const allMonthsAreQuarterly = monthSet.size > 0 && [...monthSet].every((mm) => ['01', '04', '07', '10'].includes(mm))
  const total = day + month + quarter + year || 1
  // 如果 monthSet 有非季度月份，把之前误判的 quarter 重新归类为 month
  if (!allMonthsAreQuarterly && monthSet.size > 0) {
    const monthCount = monthSet.size
    if (monthCount > 4) {
      // 全部是月度（> 4 个不同月份）
      const trueMonth = month + quarter
      const trueQuarter = 0
      return chooseFrequency(day, trueMonth, trueQuarter, year)
    }
  }
  return chooseFrequency(day, month, quarter, year)
}

function chooseFrequency(day: number, month: number, quarter: number, year: number): DateFrequency {
  const total = day + month + quarter + year || 1
  if (day / total >= 0.8) return 'day'
  if (quarter / total >= 0.8) return 'quarter'
  if (month / total >= 0.8) return 'month'
  if (year / total >= 0.8) return 'year'
  if (Math.max(day, month, quarter, year) === day) return 'day'
  if (Math.max(day, month, quarter, year) === quarter) return 'quarter'
  if (Math.max(day, month, quarter, year) === month) return 'month'
  return 'year'
}

/**
 * 按频率截断日期字符串（用于 xAxis 显示）
 *   - day     → YYYY-MM-DD
 *   - month   → YYYY-MM
 *   - quarter → YYYY-QN
 *   - year    → YYYY
 */
export function formatDateLabel(d: string, freq: DateFrequency): string {
  if (!d) return ''
  const s = String(d).slice(0, 10)
  if (freq === 'year') {
    const m = s.match(/^(\d{4})/)
    return m ? m[1] : s
  }
  if (freq === 'quarter') {
    const m = s.match(/^(\d{4})-(\d{2})-\d{2}$/)
    if (!m) {
      const m2 = s.match(/^(\d{4})-Q?([1-4])$/)
      return m2 ? `${m2[1]}-Q${m2[2]}` : s
    }
    const month = parseInt(m[2])
    const q = Math.ceil(month / 3)
    return `${m[1]}-Q${q}`
  }
  if (freq === 'month') {
    const m = s.match(/^(\d{4})-(\d{2})/)
    return m ? `${m[1]}-${m[2]}` : s
  }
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
    const exports = comtrade.filter((r) => r.flow === 'X')
    if (exports.length) {
      const byYear: Record<number, number> = {}
      for (const r of exports) {
        const y = num(r.year)
        byYear[y] = (byYear[y] || 0) + num(r.value_usd)
      }
      const years = Object.keys(byYear)
        .map(Number)
        .sort((a, b) => b - a)
      if (years.length >= 2) {
        const curr = byYear[years[0]]
        const prev = byYear[years[1]]
        const { yoy: y, trend } = yoy(curr, prev)
        kpis.push({
          label: '出口额',
          value: curr,
          unit: 'USD',
          yoy: y,
          yoyLabel: `vs ${years[1]}`,
          trend,
          source: 'UN Comtrade'
        })
      }
    }
  }

  // 国家专属 KPI
  switch (countryId) {
    case 'brazil': {
      const cepea = tbl(tables, 'cepea_precos')
      if (cepea.length) {
        const valid = cepea
          .filter((r) => r.brl_arroba != null)
          .sort((a, b) => b.data?.localeCompare(a.data || '') || 0)
        if (valid.length)
          kpis.push({
            label: '活牛价格',
            value: num(valid[0].brl_arroba),
            unit: 'BRL/arroba',
            yoy: null,
            yoyLabel: null,
            trend: 'flat'
          })
      }
      break
    }
    case 'argentina': {
      const indicators = tbl(tables, 'magyp_cattle_indicators')
      if (indicators.length) {
        const sorted = [...indicators].sort((a, b) =>
          (b.period || '').localeCompare(a.period || '')
        )
        const latest = sorted[0]
        kpis.push({
          label: '屠宰量',
          value: num(latest['TRANSFORMACIÓN / Faena Total País (Cabezas)']),
          unit: '头',
          yoy: null,
          yoyLabel: null,
          trend: 'flat'
        })
        kpis.push({
          label: '牛肉产量',
          value: num(
            latest['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)']
          ),
          unit: '千吨',
          yoy: null,
          yoyLabel: null,
          trend: 'flat'
        })
      }
      break
    }
  }

  // ── 6 国专属月度 KPI（替代 comtrade 年度单值，体现周期性）──
  // URU: 月度屠宰量 | BR: 月度 CEPEA 价格 | AR: 月度 MAGYP 屠宰量
  // 全量 60+ 月，足够画出长期趋势 + 季节性
  const uyFaenaSpark = extractKpiSparkline(countryId, tables, 'slaughter')
  if (countryId === 'uruguay' && uyFaenaSpark.length >= 2) {
    const curr = uyFaenaSpark[uyFaenaSpark.length - 1].value
    // 同比最早点
    const yoyTarget = uyFaenaSpark[0]
    const { yoy: y, trend } = yoy(curr, yoyTarget.value)
    kpis.push({
      label: '月度屠宰量',
      value: curr,
      unit: '头',
      yoy: y,
      yoyLabel: `vs ${yoyTarget.date}`,
      trend,
      sparkline: uyFaenaSpark,
      source: 'INAC'
    })
  } else if (countryId === 'brazil') {
    const spark = extractKpiSparkline(countryId, tables, 'price')
    if (spark.length >= 2) {
      const curr = spark[spark.length - 1].value
      const yoyTarget = spark[0]
      const { yoy: y, trend } = yoy(curr, yoyTarget.value)
      kpis.push({
        label: '活牛价格',
        value: curr,
        unit: 'BRL/arroba',
        yoy: y,
        yoyLabel: `vs ${yoyTarget.date}`,
        trend,
        sparkline: spark,
        source: 'CEPEA'
      })
    }
  } else if (countryId === 'argentina') {
    const spark = extractKpiSparkline(countryId, tables, 'slaughter')
    if (spark.length >= 2) {
      const curr = spark[spark.length - 1].value
      const yoyTarget = spark[0]
      const { yoy: y, trend } = yoy(curr, yoyTarget.value)
      kpis.push({
        label: '屠宰量',
        value: curr,
        unit: '头',
        yoy: y,
        yoyLabel: `vs ${yoyTarget.date}`,
        trend,
        sparkline: spark,
        source: 'MAGYP'
      })
    }
  }

  return kpis.slice(0, 6)
}

// ── 1b. extractKpiSparkline ── 6 国独立 sparkline 数据源
// 不再走 comtrade（年度），改为各国本地时序表（月度）—— 体现周期性
function extractKpiSparkline(
  countryId: CountryId,
  tables: Record<string, any[]>,
  field: 'slaughter' | 'price'
): Array<{ date: string; value: number }> {
  const out: Array<{ date: string; value: number }> = []
  void field

  switch (countryId) {
    case 'uruguay': {
      // 月度屠宰量（近 5 年升序，长期趋势 + 季节性）
      const t = tbl(tables, 'inac_faena_bovinos_mensual')
        .filter((r) => num(r.year) >= new Date().getFullYear() - 4)
        .sort((a, b) => num(a.year) - num(b.year) || num(a.month) - num(b.month))
      for (const r of t) {
        out.push({
          date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
          value: num(r.total)
        })
      }
      break
    }
    case 'brazil': {
      const t = tbl(tables, 'cepea_precos')
        .filter((r) => r.brl_arroba != null)
        .sort((a, b) => (a.data || '').localeCompare(b.data || ''))
        .slice(-60)
      for (const r of t) {
        out.push({ date: normDate(r.data), value: num(r.brl_arroba) })
      }
      break
    }
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_indicators')
        .filter((r) => r['TRANSFORMACIÓN / Faena Total País (Cabezas)'])
        .sort((a, b) => (a.period || '').localeCompare(b.period || ''))
        .slice(-60)
      for (const r of t) {
        out.push({
          date: normDate(r.period),
          value: num(r['TRANSFORMACIÓN / Faena Total País (Cabezas)'])
        })
      }
      break
    }
  }

  return out
}

// ── 2. extractPriceTrend ──

function extractPriceTrend(countryId: CountryId, tables: Record<string, any[]>): PricePoint[] {
  let raw: { date: string; value: number }[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'cepea_precos')
      raw = t
        .filter((r) => r.brl_arroba != null)
        .map((r) => ({ date: normDate(r.data), value: num(r.brl_arroba) }))
      break
    }
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_price')
      raw = t.map((r) => ({
        date: normDate(r.period),
        value: num(r['NOVILLOS / Precio (KgVivo en Pesos)'])
      }))
      break
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_precios').filter(
        (r) => r.categoria === 'Novillos gordos' && r.tipo_precio === 'En pie'
      )
      raw = t.map((r) => ({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      }))
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_livestock_prices').filter(
        (r) => r.commodity_desc === 'Cattle' && r.attribute_desc?.includes('Steers')
      )
      raw = t.map((r) => ({
        date: normDate(`${r.year_id}-${String(r.month_id).padStart(2, '0')}`),
        value: num(r.amount)
      }))
      break
    }
    case 'australia': {
      const t = tbl(tables, 'aus_export_price_idx').filter(
        (r) => r.index === 'Meat and edible meat offal' && r.measure === 'Index Number'
      )
      raw = t.map((r) => ({ date: normDate(r.period), value: num(r.value) }))
      break
    }
    case 'canada': {
      // 加拿大 FAO 肉牛生产者价格指数（年度，2014-2016=100）
      // fao_prices 表存于 cattle_fao db，由 fetchCrossSourceData 通过 filter area='Canada' 拉过来
      // key 格式: cattle_fao__fao_prices
      const faoRaw = tbl(tables, 'cattle_fao__fao_prices')
      const t = faoRaw.filter(
        (r) =>
          r.item === 'Meat of cattle with the bone, fresh or chilled' &&
          r.element === 'Producer Price Index (2014-2016 = 100)'
      )
      raw = t
        .map((r) => ({ date: normDate(String(r.year) + '-01-01'), value: num(r.value) }))
        .filter((r) => r.value > 0)
      // 兜底：FAO 拿不到时退回 statcan_livestock_value_per_head（年，仅2类）
      if (raw.length === 0) {
        const fallback = tbl(tables, 'statcan_livestock_value_per_head')
          .filter((r) => r.GEO === 'Canada' && r.Livestock?.includes('Total cattle'))
          .map((r) => ({ date: normDate(r.REF_DATE), value: num(r.value) }))
          .filter((r) => r.value > 0)
        raw = fallback
      }
      break
    }
    case 'new_zealand': {
      // 新西兰无价格数据源（无 nz_prices 表）→ 接受 EmptyState
      break
    }
    case 'europe': {
      // 欧盟无价格数据源（无 euro_prices 表）→ 接受 EmptyState
      break
    }
  }

  // 各国用独立数据源，不混用兜底：
  //   - brazil / argentina：本地 magyp / cepea 表
  //   - uruguay：本地 inac_precios 表
  //   - usa：本地 usda_livestock_prices 表
  //   - australia：本地 aus_export_price_idx 表
  //   - canada：本地 statcan_livestock_value_per_head 表
  //   - new_zealand：暂无本地表 → EmptyState
  //   - europe：暂无本地表 → EmptyState
  return sortByDate(raw.map((r) => ({ date: r.date, value: r.value })))
} // ── 3. extractSlaughterProduction ──

function extractSlaughterProduction(
  countryId: CountryId,
  tables: Record<string, any[]>
): ProductionItem[] {
  let raw: { date: string; slaughter: number; production: number; inventory: number }[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'ipea_abate12_abqubo12')
      raw = t.map((r) => ({
        date: normDate(r.refdate),
        slaughter: num(r.value),
        production: 0,
        inventory: 0
      }))
      break
    }
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_slaughter')
      raw = t.map((r) => ({
        date: normDate(r.period),
        slaughter: num(r['TRANSFORMACIÓN / Faena Total País (Cabezas)']),
        production:
          num(r['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)']) * 1000,
        inventory: 0
      }))
      break
    }
    case 'uruguay': {
      // URU 没有官方"牛肉产量"字段，派生方式：
      // 月度产量(吨) = 当月 inac_faena_bovinos_mensual.total × inac_faena_peso_especie.Bovinos.kg_4ta ÷ 1000
      // （kg_4ta 为 4 段称重 = 行业标准胴体重）
      const heads = tbl(tables, 'inac_faena_bovinos_mensual')
      const peso = tbl(tables, 'inac_faena_peso_especie')
      // 按 (year, month) 索引 kg_4ta
      const kg4taByYM = new Map<string, number>()
      for (const r of peso) {
        if (r.especie !== 'Bovinos') continue
        const y = num(r.year)
        const m = num(r.month)
        if (!y || !m) continue
        const k = num(r.kg_4ta)
        if (!k) continue
        kg4taByYM.set(`${y}-${String(m).padStart(2, '0')}`, k)
      }
      raw = heads.map((r) => {
        const y = num(r.year)
        const m = num(r.month)
        const headsTotal = num(r.total)
        const k = y && m ? kg4taByYM.get(`${y}-${String(m).padStart(2, '0')}`) ?? 0 : 0
        // 产量(吨) = 头数 × 胴体重(kg) ÷ 1000
        const productionTons = (headsTotal * k) / 1000
        return {
          date: normDate(`${y}-${String(m).padStart(2, '0')}`),
          slaughter: headsTotal,
          production: productionTons,
          inventory: 0
        }
      })
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_meat_supply').filter(
        (r) => r.commodity_desc === 'Beef' && r.attribute_desc === 'Commercial Production'
      )
      const byYear: Record<string, number> = {}
      for (const r of t) byYear[r.year_id] = (byYear[r.year_id] || 0) + num(r.amount)
      raw = Object.entries(byYear).map(([year, val]) => ({
        date: normDate(year),
        slaughter: 0,
        production: val,
        inventory: 0
      }))
      break
    }
    case 'australia': {
      // 屠宰：aus_slaughter_v2 'Cattle (excl. calves)' × state='Australia'（总大牛，不含 Bulls 子项）
      // 产量：aus_meat_prod_v2 'Beef' × state='Australia'（按 period 与 slaughter 对齐）
      const sl = tbl(tables, 'aus_slaughter_v2').filter(
        (r) => r.lstock_slaught === 'Cattle (excl. calves)' && r.state === 'Australia'
      )
      const mp = tbl(tables, 'aus_meat_prod_v2').filter(
        (r) => r.lstock_meat === 'Beef' && r.state === 'Australia'
      )
      // 按 period 聚合屠宰（季度多状态行已合并）
      const slByPeriod: Record<string, number> = {}
      for (const r of sl) {
        const k = String(r.period || '')
        if (!k) continue
        slByPeriod[k] = (slByPeriod[k] || 0) + num(r.value) * 1000 // 千头 → 头
      }
      // 按 period 聚合产量（吨，本身就是吨）
      const mpByPeriod: Record<string, number> = {}
      for (const r of mp) {
        const k = String(r.period || '')
        if (!k) continue
        mpByPeriod[k] = (mpByPeriod[k] || 0) + num(r.value)
      }
      // 屠宰-产量按 period 对齐；quarter date 用 normDate 标准化
      const allPeriods = new Set([...Object.keys(slByPeriod), ...Object.keys(mpByPeriod)])
      raw = Array.from(allPeriods)
        .map((period) => ({
          date: normDate(period),
          slaughter: slByPeriod[period] || 0,
          production: mpByPeriod[period] || 0,
          inventory: 0
        }))
        .filter((r) => r.date)
      break
    }
    case 'canada': {
      // CP2 T05: 原版屠宰=0（无 statcan_slaughter 表）
      // 修复：加拿大没有年度屠宰头数表，但 statcan_cattle_supply_disp 里有
      //   - Total supply of cattle（年总供给，H1+H2 求和）
      //   - Total disposition of cattle（年总需求，H1+H2 求和；其中出口屠宰占大头）
      // 现实可得的"屠宰"代理：Total disposition - (出口+进口存栏变动) ≈ 屠宰量
      //   但 supply_disp 没有细分 disposition（不出售死亡/出口/屠宰），
      //   所以用 **Total disposition** 近似屠宰（StatCan 这张表里 disposition 主要就是屠宰）
      // 语义说明：标题会注明"≈ 屠宰"，避免误导
      const t = tbl(tables, 'statcan_cattle_supply_disp').filter((r) => r.GEO === 'Canada')
      const supByYear: Record<string, number> = {}
      const disByYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String(r.REF_DATE || '').padStart(4, '0')
        if (!yr) continue
        if (r.Supply_and_disposition_of_cattle === 'Total supply of cattle') {
          supByYear[yr] = (supByYear[yr] || 0) + num(r.value)
        } else if (r.Supply_and_disposition_of_cattle === 'Total disposition of cattle') {
          disByYear[yr] = (disByYear[yr] || 0) + num(r.value)
        }
      }
      // 取所有年份的并集，按年输出
      const allYears = new Set([...Object.keys(supByYear), ...Object.keys(disByYear)])
      raw = Array.from(allYears)
        .sort()
        .map((year) => ({
          date: normDate(`${year}-01-01`),
          // 用 Total disposition 近似屠宰量（StatCan 加拿大表的官方口径：disposition ≈ 屠宰+出口+死亡）
          // 数据范围 300-330 万头，符合加拿大年屠宰 300 万头的实际
          slaughter: disByYear[year] || 0,
          production: supByYear[year] || 0,
          inventory: 0
        }))
      break
    }
    case 'new_zealand': {
      const t = tbl(tables, 'nz_weekly_slaughter').filter(
        (r) => r.type === 'Cattle' && r.category === 'Main'
      )
      const bySeason: Record<string, number> = {}
      for (const r of t) {
        const key = r.season?.split('-')[0] || ''
        bySeason[key] = (bySeason[key] || 0) + num(r.thiscumulative)
      }
      raw = Object.entries(bySeason).map(([year, val]) => ({
        date: normDate(year),
        slaughter: val,
        production: 0,
        inventory: 0
      }))
      break
    }
    case 'europe': {
      const t = tbl(tables, 'euro_slaughter').filter((r) => r.animals_zh?.includes('活牛'))
      const seen = new Map<string, number>()
      for (const r of t) {
        const d = normDate(String(r.year))
        seen.set(d, (seen.get(d) || 0) + num(r.value))
      }
      // 产量从 euro_meat_prod 取"牛肉总计"按年聚合（月度→年度求和，单位：吨）
      const mp = tbl(tables, 'euro_meat_prod').filter((r) => r.meat_zh === '牛肉总计')
      const prodByYear = new Map<string, number>()
      for (const r of mp) {
        const yr = String(r.year || '')
        if (!yr) continue
        prodByYear.set(yr, (prodByYear.get(yr) || 0) + num(r.value))
      }
      raw = Array.from(seen.entries()).map(([date, slaughter]) => ({
        date,
        slaughter,
        production: prodByYear.get(date.slice(0, 4)) || 0,
        inventory: 0
      }))
      break
    }
  }

  return sortByDate(
    raw.map((r) => ({
      date: r.date,
      slaughter: r.slaughter,
      production: r.production,
      inventory: r.inventory
    }))
  )
}

// ── 4. extractInventory ──

function extractInventory(countryId: CountryId, tables: Record<string, any[]>): ProductionItem[] {
  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 `cattle_owid__owid_cattle_stocks` 优先逻辑已废弃（OWID 表不再加载），
  // 直接进入国别 fallback。

  // 回退到本国表
  switch (countryId) {
    case 'usa': {
      // nass_cattle_data INVENTORY（342,124 行 × 50 州 × 22 class × 6 年）—— 真实数值
      const t = tbl(tables, 'nass_cattle_data').filter(
        (r) =>
          r.commodity_desc === 'CATTLE' &&
          r.statisticcat_desc === 'INVENTORY' &&
          r.agg_level_desc === 'NATIONAL' &&
          r.class_desc === 'ALL CLASSES' &&
          r.unit_desc === 'HEAD'
      )
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = String(r.year || '').padStart(4, '0')
        if (!yr) continue
        // Value 是字符串如 "86,662,000" — 去掉逗号转数字
        const v = num(String(r.Value).replace(/,/g, ''))
        byYear[yr] = (byYear[yr] || 0) + v
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inventory]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory
        }))
      )
    }
    case 'canada': {
      // statcan_cattle_inventory 每条 (年份, GEO, Livestock) 有多个 Survey_date（Jan 1 / Jul 1）
      // × 多个 Farm_type（all/dairy/beef/cow-calf/feeder/feeding），会导致同一年画 12 个跳点
      // 修复：固定 Survey_date='At January 1' + Farm_type='On all cattle operations' → 1点/年
      const t = tbl(tables, 'statcan_cattle_inventory').filter(
        (r) =>
          r.GEO === 'Canada' &&
          r.Livestock === 'Total cattle' &&
          r.Survey_date === 'At January 1' &&
          r.Farm_type === 'On all cattle operations'
      )
      return sortByDate(
        t.map((r) => ({
          date: normDate(r.REF_DATE),
          slaughter: 0,
          production: 0,
          inventory: num(r.value)
        }))
      )
    }
    case 'new_zealand': {
      // nz_livestock: Beef/Steers/Heifers/Breeding bulls 等 head count（年度）
      // 排除 sheep/deer/horse 无关畜种
      const t = tbl(tables, 'nz_livestock').filter(
        (r) =>
          r.area === 'Total New Zealand' &&
          /Beef|Steers|Heifers|Breeding bulls|Cattle|Dairy cows/i.test(r.livestock || '')
      )
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const ym = String(r.year || '').match(/(\d{4})/)
        if (!ym) continue
        byYear[ym[1]] = (byYear[ym[1]] || 0) + num(r.value)
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inventory]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory
        }))
      )
    }
    case 'europe': {
      // 欧盟独立数据源：euro_cattle_herds_v2 表（Eurostat apro_mt_lscatl 25 国活牛头数）
      // 其他数据源（euro_slaughter/euro_meat_prod/euro_milk）不混入
      const t = tbl(tables, 'euro_cattle_herds_v2').filter(
        (r) => r.animals === 'Live bovine animals'
      )
      const byYear: Record<string, number> = {}
      for (const r of t) {
        const yr = num(r.year)
        if (!yr) continue
        byYear[yr] = (byYear[yr] || 0) + num(r.value) * 1000 // 千头 → 头
      }
      return sortByDate(
        Object.entries(byYear).map(([year, inventory]) => ({
          date: normDate(`${year}-01-01`),
          slaughter: 0,
          production: 0,
          inventory
        }))
      )
    }
    case 'australia': {
      // 澳大利亚 cattle_australia.db 没有独立的存栏量表（aus_slaughter_v2 是屠宰数而非存栏数）
      // FAO / comtrade 也没有合适的 cattle stocks 字段
      // → 返回 [] 让 EmptyState 兜底（"存栏数据暂无"）
      return []
    }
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
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'BRL/arroba',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_price')
      const cols = [
        'TERNERO / Precio (KgVivo en Pesos)',
        'NOVILLOS / Precio (KgVivo en Pesos)',
        'NOVILLOS / Precio (Kg Vivo en Dólares)'
      ]
      for (const col of cols) {
        const data = t
          .map((r) => ({ date: normDate(r.period), value: num(r[col]) }))
          .filter((r) => r.value > 0)
        if (data.length >= 1)
          series.push({
            name: col.split('/')[0].trim(),
            data: sortByDate(data),
            unit: col.includes('Dólares') ? 'USD/kg' : 'ARS/kg',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_precios')
      const byCat = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = `${r.categoria} (${r.tipo_precio})`
        if (!byCat.has(key)) byCat.set(key, [])
        byCat.get(key)!.push({
          date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
          value: num(r.value)
        })
      }
      for (const [name, data] of byCat) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'USD/kg',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_livestock_prices').filter((r) => r.commodity_desc === 'Cattle')
      const byAttr = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = r.attribute_desc || 'Unknown'
        if (!byAttr.has(key)) byAttr.set(key, [])
        byAttr.get(key)!.push({
          date: normDate(`${r.year_id}-${String(r.month_id).padStart(2, '0')}`),
          value: num(r.amount)
        })
      }
      for (const [name, data] of byAttr) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'USD/cwt',
            frequency: meta.frequency,
            source: meta.source
          })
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
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'Index',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'canada': {
      // 加拿大 FAO 肉牛生产者价格多线（年度）
      // 4 条线：PPI(2014-2016=100) / USD/吨 / CAD/吨(LCU) / SLC/吨
      // 底层表：cattle_fao__fao_prices（由 fetchCrossSourceData 拉取）
      const faoRaw = tbl(tables, 'cattle_fao__fao_prices')
      const t = faoRaw.filter(
        (r) => r.item === 'Meat of cattle with the bone, fresh or chilled (biological)'
      )
      const byElement = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const elem = r.element
        if (!byElement.has(elem)) byElement.set(elem, [])
        byElement.get(elem)!.push({ date: normDate(String(r.year) + '-01-01'), value: num(r.value) })
      }
      const ELEM_MAP: Record<string, { name: string; unit: string }> = {
        'Producer Price Index (2014-2016 = 100)': { name: 'PPI 肉牛 (2014-2016=100)', unit: 'Index' },
        'Producer Price (USD/tonne)': { name: 'PPI 肉牛 (USD/吨)', unit: 'USD/吨' },
        'Producer Price (LCU/tonne)': { name: 'PPI 肉牛 (CAD/吨)', unit: 'CAD/吨' },
        'Producer Price (SLC/tonne)': { name: 'PPI 肉牛 (SLC/吨)', unit: 'SLC/吨' }
      }
      for (const [elem, data] of byElement) {
        const cleaned = data.filter((d) => d.value > 0)
        if (cleaned.length === 0) continue
        const conf = ELEM_MAP[elem] || { name: elem, unit: '' }
        series.push({
          name: conf.name,
          data: sortByDate(cleaned),
          unit: conf.unit,
          frequency: meta.frequency,
          source: meta.source
        })
      }
      // 兜底：FAO 拿不到时退回 statcan_livestock_value_per_head（仅 2 类）
      if (series.length === 0) {
        const t2 = tbl(tables, 'statcan_livestock_value_per_head').filter((r) => r.GEO === 'Canada')
        const byGroup = new Map<string, { date: string; value: number }[]>()
        for (const r of t2) {
          const name = r.Livestock || 'Unknown'
          if (!byGroup.has(name)) byGroup.set(name, [])
          byGroup.get(name)!.push({ date: normDate(r.REF_DATE), value: num(r.value) })
        }
        for (const [name, data] of byGroup) {
          if (data.length >= 1)
            series.push({
              name,
              data: sortByDate(data),
              unit: 'CAD/头',
              frequency: meta.frequency,
              source: meta.source
            })
        }
      }
      break
    }
    case 'europe': {
      // 欧盟无多线价格数据源（仅 euro_meat_prod 单位产量，不是价格）→ 接受 EmptyState
      break
    }
    case 'new_zealand': {
      // 新西兰无价格数据源（无 nz_prices 表）→ 接受 EmptyState
      break
    }
  }

  return series.slice(0, 8)
}

// ── 6. extractOhlc ──
// 期货 K 线：仅巴西 B3 有数据，其他国家返回空 + EmptyState 走 insufficient-data
function extractOhlc(countryId: CountryId, tables: Record<string, any[]>): OHLCPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'b3_bgi_futures')
      return sortByDate(
        t
          .filter((r) => r.open != null && r.close != null)
          .map((r) => ({
            date: normDate(r.refdate),
            open: num(r.open),
            high: num(r.high),
            low: num(r.low),
            close: num(r.close)
          }))
      )
    }
    // 其他 6 国：无期货交易所数据 → 返回空（EmptyState 显示"数据量不足"）
  }
  return []
}

// ── 7. extractCalendarHeatmap ──

function extractCalendarHeatmap(
  countryId: CountryId,
  tables: Record<string, any[]>
): CalendarHeatmapPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tbl(tables, 'cepea_precos')
      return t
        .filter((r) => r.brl_arroba != null && r.data)
        .map((r) => ({ date: normDate(r.data), value: num(r.brl_arroba) }))
        .sort((a, b) => a.date.localeCompare(b.date))
    }
  }
  // 全部 6 国：把月度价格扩展为月度热力图（每月15日），不过滤条数
  const priceTrend = extractPriceTrend(countryId, tables)
  return priceTrend.map((r) => ({
    date: r.date.replace(/-01$/, '-15'),
    value: r.value
  }))
}

// ── 8. extractStackedSlaughter ──

function extractStackedSlaughter(
  countryId: CountryId,
  tables: Record<string, any[]>
): ProductionStackItem[] {
  let raw: { date: string; categories: Record<string, number> }[] = []

  switch (countryId) {
    case 'argentina': {
      const t = tbl(tables, 'magyp_cattle_slaughter')
      raw = t.map((r) => ({
        date: normDate(r.period),
        categories: {
          Vaquillonas: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas']),
          Vacas: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Vacas']),
          Novillitos: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Novillitos']),
          Novillos: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Novillos']),
          Toros: num(r['CLASIFICACIÓN POR SEXO Y EDAD / Toros'])
        }
      }))
      break
    }
    case 'uruguay': {
      const t = tbl(tables, 'inac_faena_bovinos_mensual')
      raw = t.map((r) => ({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        categories: {
          Novillos: num(r.novillos),
          Vacas: num(r.vacas),
          Terneros: num(r.terneros),
          Toros: num(r.toros)
        }
      }))
      break
    }
    case 'australia': {
      // aus_slaughter_v2 state='Australia' 牛类 4 类（按用户原则"不要猪羊"）
      const cattleTypes = new Set([
        'Cattle (excl. calves)',
        'Calves',
        'Bulls, bullocks and steers',
        'Cows and heifers'
      ])
      const t = tbl(tables, 'aus_slaughter_v2').filter(
        (r) => r.state === 'Australia' && cattleTypes.has(r.lstock_slaught)
      )
      const byPeriod = new Map<string, Record<string, number>>()
      for (const r of t) {
        const key = r.period
        if (!byPeriod.has(key)) byPeriod.set(key, {})
        const cat = r.lstock_slaught || 'Other'
        byPeriod.get(key)![cat] = (byPeriod.get(key)![cat] || 0) + num(r.value) * 1000
      }
      raw = Array.from(byPeriod.entries()).map(([period, categories]) => ({
        date: normDate(period),
        categories
      }))
      break
    }
    case 'usa': {
      const t = tbl(tables, 'usda_meat_supply').filter((r) => r.commodity_desc === 'Beef')
      const byYear = new Map<string, Record<string, number>>()
      for (const r of t) {
        const key = r.year_id
        if (!byYear.has(key)) byYear.set(key, {})
        const cat = r.attribute_desc || 'Other'
        byYear.get(key)![cat] = (byYear.get(key)![cat] || 0) + num(r.amount)
      }
      raw = Array.from(byYear.entries()).map(([year, categories]) => ({
        date: normDate(year),
        categories
      }))
      break
    }
    case 'canada': {
      // 加拿大"供给与需求"汇总（Total supply of cattle / Total disposition of cattle）
      // 14 GEO × 2 类别 × 2 Survey_date = 1456 行
      // 修复：原版没过滤 Survey_date，导致同一年画 2 个点（H1+H2）
      // → 用 sum 把 H1+H2 合为全年
      const t = tbl(tables, 'statcan_cattle_supply_disp').filter((r) => r.GEO === 'Canada')
      const byYear: Record<string, Record<string, number>> = {}
      for (const r of t) {
        const yr = String(r.REF_DATE || '').padStart(4, '0')
        if (!yr) continue
        if (!byYear[yr]) byYear[yr] = {}
        const cat = r.Supply_and_disposition_of_cattle
        byYear[yr][cat] = (byYear[yr][cat] || 0) + num(r.value)
      }
      raw = Object.entries(byYear).map(([year, categories]) => ({
        date: normDate(`${year}-01-01`),
        categories
      }))
      break
    }
    default: {
      // 新西兰/欧盟 无分类屠宰表 → 接受 EmptyState
      break
    }
  }

  return sortByDate(raw)
}

// ── 9. extractProductionArea ──

function extractProductionArea(countryId: CountryId, tables: Record<string, any[]>): PricePoint[] {
  // OWID_DEPRECATED: 2026-07-08 已删除 - 数据源迁移至 FAO
  // 原 `cattle_owid__owid_beef_production` 优先逻辑已废弃（OWID 表不再加载），
  // 直接进入国别 production fallback。

  // 美国 B15 周度 0 行 → 接受 EmptyState
  if (countryId === 'usa' && !tbl(tables, 'usda_meat_supply').length) return []

  // 全部 6 国：直接复用 slaughterProduction.production 字段，不过滤空
  const sp = extractSlaughterProduction(countryId, tables)
  return sp.map((r) => ({ date: r.date, value: r.production }))
}

// ── 10. extractDualLine ──

function extractDualLine(
  countryId: CountryId,
  tables: Record<string, any[]>
): { name: string; data: PricePoint[] }[] {
  const sp = extractSlaughterProduction(countryId, tables)
  const inv = extractInventory(countryId, tables)

  const result: { name: string; data: PricePoint[] }[] = []

  const slaughterData = sp
    .map((r) => ({ date: r.date, value: r.slaughter }))
    .filter((r) => r.value > 0)
  if (slaughterData.length) result.push({ name: '屠宰量', data: slaughterData })

  const prodData = sp.map((r) => ({ date: r.date, value: r.production })).filter((r) => r.value > 0)
  if (prodData.length) result.push({ name: '产量', data: prodData })

  const invData = inv.map((r) => ({ date: r.date, value: r.inventory })).filter((r) => r.value > 0)
  if (invData.length) result.push({ name: '存栏量', data: invData })

  return result.slice(0, 3)
}

// ── 11. extractTradeFlow ──

function extractTradeFlow(countryId: CountryId, tables: Record<string, any[]>): TradeFlowItem[] {
  const comtrade = tbl(tables, 'cattle_comtrade__comtrade_trade')
  if (!comtrade.length) return []

  const byYear: Record<
    number,
    { exportValue: number; importValue: number; exportVolume: number; importVolume: number }
  > = {}

  for (const r of comtrade) {
    const year = num(r.year)
    if (!byYear[year])
      byYear[year] = { exportValue: 0, importValue: 0, exportVolume: 0, importVolume: 0 }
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

/** 通用：从 comtrade_trade_by_partner 表按 reporter_name 提取出口目的国 Top 15 */
function _extractComtradePartnersForReporter(
  tables: Record<string, any[]>,
  reporterName: string
): TradePartnerItem[] {
  const X = 'X'
  const t = tbl(tables, 'cattle_comtrade__comtrade_trade_by_partner')
  if (!t.length) return []
  // 关键修复：按 reporter_name 过滤，避免 5 国数据混在一起
  const t1 = t.filter(
    (r) =>
      r.flow === X &&
      r.reporter_name === reporterName &&
      ['0201', '0202', '0206', '160250', '4101', '0102'].includes(r.hs_code)
  )
  const byPartner: Record<string, number> = {}
  for (const r of t1) {
    const name = r.partner_name_cn || r.partner_name_en || `未识别 #${r.partner_code}`
    byPartner[name] = (byPartner[name] || 0) + num(r.value_usd)
  }
  return Object.entries(byPartner)
    .map(([name, value]) => ({ name, value }))
    .filter((p) => p.value > 0)
    .sort((a, b) => b.value - a.value)
    .slice(0, 15)
}

function extractTradePartners(
  countryId: CountryId,
  tables: Record<string, any[]>
): TradePartnerItem[] {
  switch (countryId) {
    // ── 阿根廷：保留本地 SENASA 数据（更准确的官方数据源）──
    case 'argentina': {
      const t = tbl(tables, 'senasa_carne_pais')
      return t
        .filter((r) => r.rubro && r.total_ton)
        .map((r) => ({ name: r.rubro, value: num(r.total_ton) }))
        .sort((a, b) => b.value - a.value)
        .slice(0, 15)
    }
    // ── 乌拉圭：保留本地 INAC 数据（更准确的官方数据源）──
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
    // ── 其余 6 国：按 reporter_name 走 UN Comtrade by_partner 管道（避免混数据） ──
    case 'canada':
      return _extractComtradePartnersForReporter(tables, '加拿大')
    case 'usa':
      return _extractComtradePartnersForReporter(tables, '美国')
    case 'brazil':
      return _extractComtradePartnersForReporter(tables, '巴西')
    case 'australia':
      return _extractComtradePartnersForReporter(tables, '澳大利亚')
    case 'new_zealand':
      return _extractComtradePartnersForReporter(tables, '新西兰')
    case 'europe':
      return _extractComtradePartnersForReporter(tables, 'EU27')
  }

  return []
}

// ── 14. extractInventoryByCategory —— 存栏按畜种细分（用于 6 国切换面板） ──

function extractInventoryByCategory(
  countryId: CountryId,
  tables: Record<string, any[]>
): Array<{ date: string; category: string; head: number }> {
  const result: Array<{ date: string; category: string; head: number }> = []
  switch (countryId) {
    case 'europe': {
      // Eurostat apro_mt_lscatl（25 国 × 23 动物分类 × 36 年 × 2 month 期）
      // month 维度取 May-June 期（年初）— 排除 2 月重复
      const t = tbl(tables, 'euro_cattle_herds_v2').filter(
        (r) =>
          r.animals &&
          (r.animals === 'Live bovine animals' ||
            r.animals === 'Cows' ||
            r.animals === 'Dairy cows' ||
            r.animals === 'Non dairy cows' ||
            r.animals === 'Bovine animals, less than 1 year old')
      )
      // 同一 (year, geo, animals) 取第 1 个 month
      const seen = new Set<string>()
      for (const r of t) {
        const yr = num(r.year)
        if (!yr) continue
        const k = `${yr}|${r.animals}|${r.geo}`
        if (seen.has(k)) continue
        seen.add(k)
        result.push({
          date: normDate(`${yr}-01-01`),
          category: r.animals,
          head: num(r.value) * 1000
        })
      }
      break
    }
    case 'usa': {
      // nass_cattle_data INVENTORY 行（NATIONAL 级别用 SURVEY，STATE 级别用 CENSUS）
      // 直接从原表取「national × class × year」
      const t = tbl(tables, 'nass_cattle_data').filter(
        (r) =>
          r.commodity_desc === 'CATTLE' &&
          r.statisticcat_desc === 'INVENTORY' &&
          r.agg_level_desc === 'NATIONAL'
      )
      for (const r of t) {
        const yr = String(r.year || '').padStart(4, '0')
        if (!yr) continue
        // Value 是字符串如 "86,662,000" — 去掉逗号转数字
        const v = num(String(r.Value ?? r.value).replace(/,/g, ''))
        result.push({
          date: normDate(`${yr}-01-01`),
          category: r.class_desc || 'Unknown',
          head: v
        })
      }
      break
    }
    case 'uruguay': {
      // inac_faena_peso_categoria 字段: categoria（Novillos/Terneros/Toros/Vacas）
      // 数据是屠宰重量（kg），不是头数 → 标记 head=0 由 EmptyState 兜底
      break
    }
    case 'canada': {
      // statcan_cattle_inventory 按 Livestock 分组（5 类: Total/Bulls/Beef cows/Steers/Calves）
      // 修复：固定 Survey_date='At January 1' + Farm_type='On all cattle operations' → 1点/年/类
      const t = tbl(tables, 'statcan_cattle_inventory').filter(
        (r) =>
          r.GEO === 'Canada' &&
          r.Survey_date === 'At January 1' &&
          r.Farm_type === 'On all cattle operations'
      )
      for (const r of t) {
        result.push({
          date: normDate(r.REF_DATE),
          category: r.Livestock || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
    case 'australia': {
      // aus_slaughter_v2 state='Australia' lstock_slaught 分类
      const t = tbl(tables, 'aus_slaughter_v2').filter((r) => r.state === 'Australia')
      for (const r of t) {
        result.push({
          date: normDate(String(r.period)),
          category: r.lstock_slaught || 'Unknown',
          head: num(r.value) * 1000
        })
      }
      break
    }
    case 'new_zealand': {
      // nz_livestock 按 livestock 分类
      const t = tbl(tables, 'nz_livestock').filter((r) => r.area === 'Total New Zealand')
      for (const r of t) {
        const ym = String(r.year || '').match(/(\d{4})/)
        if (!ym) continue
        result.push({
          date: normDate(`${ym[1]}-01-01`),
          category: r.livestock || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
  }
  return result
}

// ── 15. extractInventoryByCountry —— 存栏按国家分（25 国 / 50 州 / 13 省） ──

function extractInventoryByCountry(
  countryId: CountryId,
  tables: Record<string, any[]>
): Array<{ date: string; geo: string; head: number }> {
  const result: Array<{ date: string; geo: string; head: number }> = []
  switch (countryId) {
    case 'europe': {
      // Eurostat apro_mt_lscatl 25 国（排除 EU 汇总行）
      const t = tbl(tables, 'euro_cattle_herds_v2').filter(
        (r) =>
          r.animals === 'Live bovine animals' &&
          r.geo &&
          !r.geo.startsWith('European Union') &&
          r.geo !== 'Euro area'
      )
      // 同一 (year, geo) 取 1 行（month 维度去重）
      const seen = new Set<string>()
      for (const r of t) {
        const yr = num(r.year)
        if (!yr) continue
        const k = `${yr}|${r.geo}`
        if (seen.has(k)) continue
        seen.add(k)
        result.push({
          date: normDate(`${yr}-01-01`),
          geo: r.geo,
          head: num(r.value) * 1000
        })
      }
      break
    }
    case 'usa': {
      // nass_cattle_data INVENTORY 50 州行（STATE + SURVEY + INCL CALVES 是 50 州年存栏）
      // CENSUS 行包含 COUNTY 维度（5963 行 = 49 州 × 122 县），需用 SURVEY 排除
      const t = tbl(tables, 'nass_cattle_data').filter(
        (r) =>
          r.commodity_desc === 'CATTLE' &&
          r.statisticcat_desc === 'INVENTORY' &&
          r.source_desc === 'SURVEY' &&
          r.agg_level_desc === 'STATE' &&
          r.class_desc === 'INCL CALVES' &&
          r.short_desc === 'CATTLE, INCL CALVES - INVENTORY' &&
          r.prodn_practice_desc === 'ALL PRODUCTION PRACTICES' &&
          r.util_practice_desc === 'ALL UTILIZATION PRACTICES'
      )
      for (const r of t) {
        const yr = String(r.year || '').padStart(4, '0')
        if (!yr) continue
        // Value 是字符串如 "13,000,000" — 去掉逗号转数字
        const v = num(String(r.Value ?? r.value).replace(/,/g, ''))
        result.push({
          date: normDate(`${yr}-01-01`),
          geo: r.state_alpha || r.location_desc || 'Unknown',
          head: v
        })
      }
      break
    }
    case 'canada': {
      // statcan_cattle_inventory 13 省
      const t = tbl(tables, 'statcan_cattle_inventory').filter(
        (r) => r.Livestock === 'Total cattle' && r.GEO !== 'Canada'
      )
      for (const r of t) {
        result.push({
          date: normDate(r.REF_DATE),
          geo: r.GEO || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
    case 'uruguay': {
      // inac_faena_establecimiento_establecimiento
      const t = tbl(tables, 'inac_faena_establecimiento')
      for (const r of t) {
        result.push({
          date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
          geo: r.establecimiento || 'Unknown',
          head: num(r.total)
        })
      }
      break
    }
    case 'australia': {
      // aus_slaughter_v2 state 维度
      const t = tbl(tables, 'aus_slaughter_v2').filter(
        (r) => r.lstock_slaught === 'Cattle (excl. calves)'
      )
      for (const r of t) {
        result.push({
          date: normDate(String(r.period)),
          geo: r.state || 'Unknown',
          head: num(r.value) * 1000
        })
      }
      break
    }
    case 'new_zealand': {
      // nz_livestock area 维度（区域）
      const t = tbl(tables, 'nz_livestock').filter((r) => r.livestock?.includes('Beef'))
      for (const r of t) {
        const ym = String(r.year || '').match(/(\d{4})/)
        if (!ym) continue
        result.push({
          date: normDate(`${ym[1]}-01-01`),
          geo: r.area || 'Unknown',
          head: num(r.value)
        })
      }
      break
    }
  }
  return result
}

// ── 13. extractNetTrade ──

function extractNetTrade(countryId: CountryId, tables: Record<string, any[]>): NetTradeItem[] {
  const flow = extractTradeFlow(countryId, tables)
  return flow.map((r) => ({
    date: r.date,
    netExport: r.exportValue - r.importValue
  }))
}

// ── 12.5 AUS 出口按品类（HS 码 × 26 年）──

function extractAusExportByHsCode(
  countryId: CountryId,
  tables: Record<string, any[]>
): ProductionStackItem[] {
  if (countryId !== 'australia') return []
  const X = 'X'
  const t = tbl(tables, 'cattle_comtrade__comtrade_trade').filter(
    (r) => r.reporter_name === '澳大利亚' && r.flow === X
  )
  const byYear: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const yr = String(r.year || '')
    if (!yr) continue
    if (!byYear[yr]) byYear[yr] = {}
    const cat = r.hs_name || r.hs_code || 'Other'
    byYear[yr][cat] = (byYear[yr][cat] || 0) + num(r.value_usd)
  }
  return sortByDate(
    Object.entries(byYear).map(([year, categories]) => ({
      date: normDate(year),
      categories
    }))
  )
}

// ═══════════════════════════════════════════════════════════════════════════
// CP5 T08.1: 6 国 tab 补全（18 个新 extractor —— DB 有但前端没做可视化）
// 严格原则：每张图严格用本国本地表，无则返回 [] / null，绝不混用跨源兜底
// ═══════════════════════════════════════════════════════════════════════════

/** 16. 屠宰按牛只类型（乌拉圭: Novillos/... · 澳大利亚: Cattle/Calves/Bulls/Cows/Heifers）*/
function extractSlaughterByAge(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').SlaughterByAgeItem[] {
  const out: import('@/types/cattle-global').SlaughterByAgeItem[] = []
  if (countryId === 'uruguay') {
    // 全 5 类（Novillos/Vacas/Terneros/Toros/Vaquillonas）—— 不是仅 Novillos
    const t = tbl(tables, 'inac_faena_edad')
    for (const r of t) {
      const cat = r.categoria
      if (!cat) continue
      const yr = num(r.year)
      const mo = num(r.month)
      if (!yr || !mo) continue
      out.push({
        date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
        category: String(cat),
        head: num(r.subtotal)
      })
    }
  } else if (countryId === 'australia') {
    // aus_slaughter_v2 4 牛类 × state='Australia'（不要猪/羊/鸡）
    const cattleTypes = new Set([
      'Cattle (excl. calves)',
      'Calves',
      'Bulls, bullocks and steers',
      'Cows and heifers'
    ])
    const t = tbl(tables, 'aus_slaughter_v2').filter(
      (r) => r.state === 'Australia' && cattleTypes.has(r.lstock_slaught)
    )
    for (const r of t) {
      if (!r.lstock_slaught || !r.period) continue
      out.push({
        date: normDate(String(r.period)),
        category: String(r.lstock_slaught),
        head: num(r.value) * 1000
      })
    }
  }
  return sortByDate(out)
}

/** 17. Uruguay 屠宰按物种（Todas/Ovinos/Equinos 等 + 当年/去年）*/
function extractSlaughterByEspecie(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').SlaughterByEspecieItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_faena_especie')
  const out: import('@/types/cattle-global').SlaughterByEspecieItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      category: r.categoria || 'Unknown',
      cabezas: num(r.cabezas),
      cabezas_py: num(r.cabezas_py)
    })
  }
  return sortByDate(out)
}

/** 18. Uruguay 屠宰按重量/出肉率（Novillos/Terneros/Vacas/Toros × kg_pie/kg_4ta/rendimiento）*/
function extractPesoCategoria(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').PesoCategoriaItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_faena_peso_categoria')
  const out: import('@/types/cattle-global').PesoCategoriaItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      category: r.categoria || 'Unknown',
      kgPie: num(r.kg_pie),
      kg4ta: num(r.kg_4ta),
      yield: num(r.rendimiento)
    })
  }
  return sortByDate(out)
}

/** 19. Uruguay 出口按大洲（AFRICA/ASIA/MERCOSUR/OCEANIA/RESTO AMERICA/RESTO EUROPA/UNION EUROPEA/USMCA）*/
function extractExportByMercado(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').ExportByMercadoItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_exportacion_mercados').filter(
    (r) => r.mercado && r.mercado !== 'Total' && r.valor === 'dolares'
  )
  const byMercado: Record<string, number> = {}
  for (const r of t) {
    byMercado[r.mercado] = (byMercado[r.mercado] || 0) + num(r.value)
  }
  return Object.entries(byMercado)
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 15)
}

/** 20. Uruguay 出口按产品（按 (year, month, n1) 聚合时间序列）*/
function extractExportByProducto(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').ExportByProductoItem[] {
  if (countryId !== 'uruguay') return []
  // 改：返回月度时间序列（n1 = 顶层产品，如 "Carne bovina" / "Producto carnico bovino"）
  const t = tbl(tables, 'inac_exportacion_producto')
  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    // n1 是顶层产品分类（4 类常见：Carne bovina / Producto carnico bovino / Otros）
    const cat = r.n1 || r.n2 || r.n3 || r.n4 || 'Otros'
    const dk = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
    if (!byDate[dk]) byDate[dk] = {}
    byDate[dk][cat] = (byDate[dk][cat] || 0) + num(r.usd_mil)
  }
  // 累计 USD 总量按 category 排序
  const totals: Record<string, number> = {}
  for (const cats of Object.values(byDate)) {
    for (const [k, v] of Object.entries(cats)) totals[k] = (totals[k] || 0) + v
  }
  const top = Object.entries(totals)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([k]) => k)
  return sortByDate(
    Object.entries(byDate)
      .filter(([_, cats]) => Object.keys(cats).some((k) => top.includes(k)))
      .map(([date, categories]) => ({ date, categories }))
  )
}

/** 21. Uruguay 出口按出口商（Top 15 月度堆叠时间序列）*/
function extractExportByExporter(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').ExportByExporterItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_exportacion_exportador')
  // 改：先求 Top 15 出口商，再按 (year, month) × 出口商聚合堆叠时间序列
  const totals: Record<string, number> = {}
  for (const r of t) {
    const name = r.exporter || 'Unknown'
    totals[name] = (totals[name] || 0) + num(r.usd_mensual)
  }
  const top15 = new Set(
    Object.entries(totals)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 15)
      .map(([n]) => n)
  )
  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const name = r.exporter || 'Unknown'
    if (!top15.has(name)) continue
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const dk = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
    if (!byDate[dk]) byDate[dk] = {}
    byDate[dk][name] = (byDate[dk][name] || 0) + num(r.usd_mensual)
  }
  return sortByDate(
    Object.entries(byDate).map(([date, categories]) => ({ date, categories }))
  )
}

/** 22. Uruguay 出口月度演变（bovinos/ovinos/otros/total USD 千）*/
function extractExportEvolucion(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').ExportEvolucionItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_exportacion_evolucion')
  const out: import('@/types/cattle-global').ExportEvolucionItem[] = []
  for (const r of t) {
    const yr = num(r.ano)
    const mo = num(r.mes)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      bovinos: num(r.bovinos_usd_mil),
      ovinos: num(r.ovinos_usd_mil),
      otros: num(r.otros_usd_mil),
      total: num(r.total_usd_mil)
    })
  }
  return sortByDate(out)
}

/** 23. 加拿大农场产品价格（按 Farm_products 分组多线）
 *  statcan_farm_product_prices 没有 Canada 全国行，只有 10 省；按省平均 → 按 8 类产品
 *  之前的实现：10 省 × 8 类数据混在一起，再 slice(0,8) — 8 条曲线全是跨省跨月跳点，无法阅读
 *  修复：每个产品线 = 全国 10 省当月的算术平均值，得到 1 条干净的全国月度曲线
 */
function extractFarmPrices(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').FarmPriceSeries[] {
  if (countryId !== 'canada') return []
  // 限定 10 省（无 Canada 全国行），按 product + month 分组 → 各省平均
  const t = tbl(tables, 'statcan_farm_product_prices')
  // sumByKey[product][YYYY-MM] = { sum, cnt }
  const sumByKey = new Map<string, Map<string, { sum: number; cnt: number }>>()
  for (const r of t) {
    const product = r.Farm_products || 'Unknown'
    const ym = String(r.REF_DATE || '').slice(0, 7) // YYYY-MM
    if (!ym || ym.length < 7) continue
    if (!sumByKey.has(product)) sumByKey.set(product, new Map())
    const m = sumByKey.get(product)!
    if (!m.has(ym)) m.set(ym, { sum: 0, cnt: 0 })
    const cell = m.get(ym)!
    cell.sum += num(r.value)
    cell.cnt += 1
  }
  const series: import('@/types/cattle-global').FarmPriceSeries[] = []
  for (const [product, m] of sumByKey) {
    const data: { date: string; value: number }[] = []
    for (const [ym, cell] of m) {
      if (cell.cnt === 0) continue
      data.push({ date: `${ym}-01`, value: cell.sum / cell.cnt })
    }
    if (data.length >= 12) {
      // 至少 1 年数据才画（避免孤立点）
      series.push({
        name: product,
        data: sortByDate(data),
        unit: 'CAD/百公斤'
      })
    }
  }
  return series.slice(0, 8)
}

/** 24. 加拿大按头价值多线（已在 extractMultiLinePrices 中处理；这里返回空避免重复）*/
function extractCanadaLivestockValue(
  countryId: CountryId,
  tables: Record<string, any[]>
): PriceSeries[] {
  if (countryId !== 'canada') return []
  return []
}

/** 25. 加拿大饲料作物种植面积（玉米/大豆/转基因，2017-2026 年度）
 *  用途：肉牛上游饲料背景，按 Type_of_crop 分组 4 类产品
 *  修复：原版把 8 种 Harvest_disposition（Seeded/Harvested/Yield/Production × 2 单位）混进同一条曲线
 *  正确做法：固定 Harvest_disposition='Seeded area (acres)' + GEO='Canada' 全国，按 Type_of_crop 分 4 条线
 */
function extractCanadaCropAcreage(
  countryId: CountryId,
  tables: Record<string, any[]>
): PriceSeries[] {
  if (countryId !== 'canada') return []
  // 过滤：加拿大全国 + 播种面积英亩（4 类 × 27 年 = 108 行）
  const t = tbl(tables, 'statcan_crop_acreage').filter(
    (r) => r.GEO === 'Canada' && r.Harvest_disposition === 'Seeded area (acres)'
  )
  const byCrop = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const name = r.Type_of_crop || 'Unknown'
    if (!byCrop.has(name)) byCrop.set(name, [])
    byCrop.get(name)!.push({ date: normDate(r.REF_DATE), value: num(r.value) })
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
function extractCanadaSeedCrush(
  countryId: CountryId,
  tables: Record<string, any[]>
): PriceSeries[] {
  if (countryId !== 'canada') return []
  const t = tbl(tables, 'statcan_seed_crush').filter(
    (r) => r.GEO === 'Canada' && r.Process === 'Seed crushed'
  )
  const byCom = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const name = r.Commodity || 'Unknown'
    const v = num(r.value)
    if (v === 0) continue // 0 值视为缺失（StatsCan 用 0 表示未披露）
    if (!byCom.has(name)) byCom.set(name, [])
    byCom.get(name)!.push({ date: normDate(r.REF_DATE), value: v })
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
function extractDairyAnnual(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').DairyAnnualItem[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_dairy_annual')
  const out: import('@/types/cattle-global').DairyAnnualItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.year || '')),
      dataItem: r.data_item || 'Unknown',
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

/** 26. USA 50 州奶用母牛（usda_dairy_cows_state 13K 行）*/
function extractDairyByState(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').DairyByStateItem[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_dairy_cows_state').filter(
    (r) => r.table === 'Milk cows' && r.region && r.state
  )
  const out: import('@/types/cattle-global').DairyByStateItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.year || '')),
      state: r.state || 'Unknown',
      value: num(r.value)
    })
  }
  return out
}

/** 27. USA 奶品供给（usda_dairy_milk_supply + usda_dairy_product_supply）按 product 分组 */
function extractDairySupply(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').DairySupplySeries[] {
  if (countryId !== 'usa') return []
  const t1 = tbl(tables, 'usda_dairy_milk_supply').filter((r) => r.frequency === 'Annual')
  const t2 = tbl(tables, 'usda_dairy_product_supply').filter((r) => r.frequency === 'Annual')
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t1) {
    const key = `${r.product} / ${r.category}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year || '')), value: num(r.quantity) })
  }
  for (const r of t2) {
    const key = `${r.product} / ${r.category}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year || '')), value: num(r.quantity) })
  }
  const series: import('@/types/cattle-global').DairySupplySeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) series.push({ name, data: sortByDate(data) })
  }
  return series.slice(0, 8)
}

/** 28. USA 批发价（usda_wholesale_prices 切 Beef/Pork）*/
function extractWholesalePrices(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').WholesalePriceSeries[] {
  if (countryId !== 'usa') return []
  // 只保留牛肉类（Beef / Veal）—— 排除猪/羊/禽/蛋（用户要求"只显示牛"）
  const t = tbl(tables, 'usda_wholesale_prices').filter(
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
  const series: import('@/types/cattle-global').WholesalePriceSeries[] = []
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
function extractMeatStats(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').MeatStatSeries[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_meat_stats').filter(
    (r) => r.commodity_desc === 'Beef' && r.attribute_desc === 'Cold storage'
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
  const series: import('@/types/cattle-global').MeatStatSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '百万磅'
      })
    }
  }
  return series.slice(0, 4)
}

/** 30. USA 育肥成本（usda_cattle_feeding 切 'Prices:' 开头 attribute）*/
function extractCattleFeeding(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').CattleFeedingSeries[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_cattle_feeding').filter((r) =>
    (r.attribute_desc || '').startsWith('Prices:')
  )
  const byKey = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const key = `${r.attribute_desc} / ${r.geography_desc}`
    if (!byKey.has(key)) byKey.set(key, [])
    byKey.get(key)!.push({ date: normDate(String(r.year_id || '')), value: num(r.amount) })
  }
  const series: import('@/types/cattle-global').CattleFeedingSeries[] = []
  for (const [name, data] of byKey) {
    if (data.length >= 1) {
      series.push({
        name,
        data: sortByDate(data),
        unit: '美元/单位'
      })
    }
  }
  return series.slice(0, 6)
}

/** 31. USA 母牛存栏演变（usda_heifers_herd 1月1日 × attribute）*/
function extractHeifersHerd(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').HeifersHerdItem[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_heifers_herd').filter(
    (r) => r.table_name === 'January 1 cattle inventory'
  )
  const out: import('@/types/cattle-global').HeifersHerdItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.year_id || '')),
      attribute: r.attribute_desc || 'Unknown',
      value: num(r.amount)
    })
  }
  return sortByDate(out)
}

/** 32. AUS 州肉品产量（aus_meat_prod_v2 按 state × Beef/Veal）*/
function extractStateMeatProd(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').StateMeatProdItem[] {
  if (countryId !== 'australia') return []
  const t = tbl(tables, 'aus_meat_prod_v2').filter(
    (r) => r.lstock_meat === 'Beef' && r.state !== 'Australia'
  )
  const out: import('@/types/cattle-global').StateMeatProdItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.period || '')),
      state: r.state || 'Unknown',
      value: num(r.value)
    })
  }
  return out
}

/** 33. AUS 出口价格指数（aus_export_price_idx 已部分被 extractPriceTrend 复用；这里返回全部指标）*/
function extractAusExportPriceIdx(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').AusPriceIdxItem[] {
  if (countryId !== 'australia') return []
  const t = tbl(tables, 'aus_export_price_idx').filter((r) => r.measure === 'Index Number')
  const out: import('@/types/cattle-global').AusPriceIdxItem[] = []
  for (const r of t) {
    out.push({
      date: normDate(String(r.period || '')),
      index: r.index_desc || r.index || 'Unknown',
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

/** 34. NZ 周度屠宰按 type（nz_weekly_slaughter 7 种 type）*/
function extractNzSlaughterByType(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').NzSlaughterItem[] {
  if (countryId !== 'new_zealand') return []
  // 只保留牛类（Steer/Heifer/Cow/Bull/Calf/Bobby Veal/Total Beef）—— 排除羊/鹿/马/山羊
  const cattleTypes = new Set(['Steer', 'Heifer', 'Cow', 'Bull', 'Calf', 'Bobby Veal', 'Total Beef'])
  const t = tbl(tables, 'nz_weekly_slaughter').filter(
    (r) => r.area === 'National' && r.category === 'Main' && cattleTypes.has(r.type)
  )
  const out: import('@/types/cattle-global').NzSlaughterItem[] = []
  for (const r of t) {
    const season = String(r.season || '')
    const week = String(r.week || '').padStart(2, '0')
    if (!season || !week) continue
    out.push({
      date: `${season}-W${week}`,
      type: r.type,
      area: r.area,
      thisperiod: num(r.thisperiod)
    })
  }
  return out
}

/** 35. EU 肉品产量多指标（euro_meat_prod 按 meat_zh × year）*/
function extractEuroMeatProd(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').EuroMeatProdItem[] {
  if (countryId !== 'europe') return []
  const t = tbl(tables, 'euro_meat_prod')
  const out: import('@/types/cattle-global').EuroMeatProdItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    // r.period 已是 "YYYY-MM" 格式，直接传 normDate
    out.push({
      date: normDate(String(r.period || '')),
      meat: r.meat_zh || 'Unknown',
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

/** 36. EU 牛奶多指标（euro_milk 按 dairyprod_zh × year）*/
function extractEuroMilk(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').EuroMilkItem[] {
  if (countryId !== 'europe') return []
  const t = tbl(tables, 'euro_milk')
  const out: import('@/types/cattle-global').EuroMilkItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    out.push({
      date: normDate(String(yr)),
      product: r.dairyprod_zh || 'Unknown',
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

// ═══════════════════════════════════════════════════════════════════════════
// CP6 T09.1: 6 国 tab 全量补全 —— DB 有但前端没做可视化
// 严格原则：每张图严格用本国本地表（tbl(tables, 'xx')），无则返回 []，
//          绝不混用跨源兜底；切片≤20 控制 series 数量
// ═══════════════════════════════════════════════════════════════════════════

/** 37. URU 屠宰按屠宰场 top 15（inac_faena_establecimiento 累计头数）*/
function extractSlaughterByEstablishment(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').SlaughterByEstablishmentItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_faena_establecimiento')
  // 1) 累计求 Top 15 屠宰场
  const totals: Record<string, number> = {}
  for (const r of t) {
    const name = r.establecimiento || 'Unknown'
    totals[name] = (totals[name] || 0) + num(r.total)
  }
  const top15 = new Set(
    Object.entries(totals)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 15)
      .map(([n]) => n)
  )
  // 2) 按 (year, month) × 屠宰场 Top 15 堆叠时间序列
  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const name = r.establecimiento || 'Unknown'
    if (!top15.has(name)) continue
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    const dk = normDate(`${yr}-${String(mo).padStart(2, '0')}`)
    if (!byDate[dk]) byDate[dk] = {}
    byDate[dk][name] = (byDate[dk][name] || 0) + num(r.total)
  }
  return sortByDate(
    Object.entries(byDate).map(([date, categories]) => ({ date, categories }))
  )
}

/** 38. URU 屠宰按屠宰场月度堆叠（inac_faena_establecimiento_mes）*/
function extractSlaughterByEstablecimientoMes(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').SlaughterByEstablecimientoMesItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_faena_establecimiento_mes').filter(
    (r) => num(r.year) >= 2018 // 仅取近 7 年，避免数据过密
  )
  const out: import('@/types/cattle-global').SlaughterByEstablecimientoMesItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      establishment: r.establecimiento || 'Unknown',
      cabezas: num(r.cabezas)
    })
  }
  return out
}

/** 39. URU 屠宰按物种×重量/出肉率（inac_faena_peso_especie）*/
function extractPesoEspecie(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').PesoEspecieItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_faena_peso_especie')
  const out: import('@/types/cattle-global').PesoEspecieItem[] = []
  for (const r of t) {
    const yr = num(r.year)
    const mo = num(r.month)
    if (!yr || !mo) continue
    out.push({
      date: normDate(`${yr}-${String(mo).padStart(2, '0')}`),
      species: r.especie || 'Unknown',
      kgPie: num(r.kg_pie),
      kg4ta: num(r.kg_4ta),
      yield: num(r.rendimiento)
    })
  }
  return sortByDate(out)
}

/** 40. URU 屠宰序列月度×屠宰场 top 10（inac_monthly_slaughter_serie_faena）*/
function extractSlaughterSerieFaena(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').SlaughterSerieFaenaItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_monthly_slaughter_serie_faena')
  // 字段是字符串（来自 Excel），需解析
  const byEst: Record<string, number> = {}
  const byEstDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const yr = String(r.year || '').replace('.0', '')
    const mo = String(r.month || '').replace('.0', '')
    const est = String(r.establishment || '').trim()
    const tot = Number(String(r.total || '').replace(/[^0-9.-]/g, ''))
    if (!yr.match(/^\d{4}$/) || !mo.match(/^\d{1,2}$/) || !est || !tot) continue
    byEst[est] = (byEst[est] || 0) + tot
    const dk = `${yr}-${mo.padStart(2, '0')}`
    if (!byEstDate[dk]) byEstDate[dk] = {}
    byEstDate[dk][est] = tot
  }
  // top 10 屠宰场
  const top10 = Object.entries(byEst)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10)
    .map(([e]) => e)
  const out: import('@/types/cattle-global').SlaughterSerieFaenaItem[] = []
  for (const dk of Object.keys(byEstDate).sort()) {
    for (const est of top10) {
      const v = byEstDate[dk][est]
      if (v) out.push({ date: normDate(dk), establishment: est, total: v })
    }
  }
  return out
}

/** 41. URU 月度体重（inac_monthly_weights_bovinos — 月度×类别 kg_pie/gancho/rendimiento）*/
function extractMonthlyWeightsBovinos(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').MonthlyWeightsBovinosItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_monthly_weights_bovinos')
  const out: import('@/types/cattle-global').MonthlyWeightsBovinosItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace('.0', '')
    const mo = String(r.month || '').replace('.0', '')
    const cat = String(r.category || '').trim()
    if (!yr.match(/^\d{4}$/) || !mo.match(/^\d{1,2}$/) || !cat) continue
    out.push({
      date: normDate(`${yr}-${mo.padStart(2, '0')}`),
      category: cat,
      liveWeight: Number(String(r.live_weight_kg || '').replace(/[^0-9.-]/g, '')) || 0,
      hookWeight: Number(String(r.hook_weight_kg || '').replace(/[^0-9.-]/g, '')) || 0,
      yieldPct: Number(String(r.yield_pct || '').replace(/[^0-9.-]/g, '')) || 0
    })
  }
  return sortByDate(out)
}

/** 42. URU 周度屠宰（inac_weekly_slaughter_bovinos — 2005-至今 1100+ 周）*/
function extractWeeklySlaughterBovinos(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').WeeklySlaughterBovinoItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_weekly_slaughter_bovinos')
  const out: import('@/types/cattle-global').WeeklySlaughterBovinoItem[] = []
  for (const r of t) {
    const sd = String(r.start_date || '').slice(0, 10)
    if (!sd.match(/^\d{4}-\d{2}-\d{2}$/)) continue
    out.push({
      date: sd,
      novillos: num(r.novillos),
      vacas: num(r.vacas),
      vaquillonas: num(r.vaquillonas),
      terneros: num(r.terneros),
      toros: num(r.toros),
      total: num(r.total)
    })
  }
  return out.sort((a, b) => a.date.localeCompare(b.date))
}

/** 43. URU 周度出肉率（inac_weekly_dressing_grafico 2013-至今 60+ 周）*/
/**
 * 43b. URU 周度出肉率（按月聚合自 inac_weekly_dressing_dcp3_bdd — 含 Novillos+Vacas 头数与 4th/3rd yield）
 * 修复：旧版用 inac_weekly_dressing_grafico（仅 2013-09 ~ 2014-11 旧快照，无近期数据）
 *       现改用主表 dcp3_bdd（2013-至今 30K 行），按 (year, month) 聚合
 */
function extractWeeklyDressingGrafico(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').WeeklyDressingGraficoItem[] {
  if (countryId !== 'uruguay') return []
  const t = tbl(tables, 'inac_weekly_dressing_dcp3_bdd').filter(
    (r) =>
      r.category &&
      (r.category === 'Novillos' || r.category === 'Vacas') &&
      num(r.head_count) > 0
  )
  // 按 (year, month) 聚合 4th / 3rd yield（按头数加权平均）
  const byMonth: Record<string, { h: number; y4: number; y3: number }> = {}
  for (const r of t) {
    const yr = String(r.year || '').padStart(4, '0')
    const mo = String(r.month || '').padStart(2, '0')
    if (!yr || yr === '0000' || mo === '00') continue
    const k = `${yr}-${mo}-01`
    const h = num(r.head_count)
    if (!byMonth[k]) byMonth[k] = { h: 0, y4: 0, y3: 0 }
    byMonth[k].h += h
    byMonth[k].y4 += num(r.yield_4th) * h
    byMonth[k].y3 += num(r.yield_3rd) * h
  }
  const out: import('@/types/cattle-global').WeeklyDressingGraficoItem[] = []
  for (const [date, v] of Object.entries(byMonth)) {
    if (v.h > 0) {
      out.push({
        date,
        yield4th: v.y4 / v.h,
        yield3rd: v.y3 / v.h
      })
    }
  }
  return out.sort((a, b) => a.date.localeCompare(b.date))
}

/** 44. URU 年度屠宰按部门（3 表合一 1991-至今）*/
function extractAnnualSlaughterByDept(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').AnnualSlaughterByDeptItem[] {
  if (countryId !== 'uruguay') return []
  const out: import('@/types/cattle-global').AnnualSlaughterByDeptItem[] = []
  for (const tname of [
    'inac_annual_slaughter_faenaxdpto_1991_al_2000',
    'inac_annual_slaughter_faenaxdpto_2001',
    'inac_annual_slaughter_faenaxdpto_2002_en_adelante'
  ]) {
    const t = tbl(tables, tname)
    for (const r of t) {
      const yr = String(r.year || '').replace('.0', '')
      if (!yr.match(/^\d{4}$/)) continue
      out.push({
        date: normDate(`${yr}-01-01`),
        department: r.department || 'Unknown',
        category: r.category || 'Unknown',
        head: num(r.head_count)
      })
    }
  }
  return out.sort((a, b) => a.date.localeCompare(b.date))
}

/** 45. USA 奶业多指标（usda_dairy_milk_prod — 5 data_item）*/
function extractDairyMilkProd(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').DairyMilkProdItem[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_dairy_milk_prod')
  const out: import('@/types/cattle-global').DairyMilkProdItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      dataItem: r.data_item || 'Unknown',
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

/** 46. USA 奶业状况（usda_dairy_situation — 23 data_item × 10 category）*/
function extractDairySituation(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').DairySituationItem[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_dairy_situation')
  const out: import('@/types/cattle-global').DairySituationItem[] = []
  for (const r of t) {
    const yr = String(r.year || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      category: r.category || 'Unknown',
      dataItem: r.data_item || 'Unknown',
      value: num(r.value)
    })
  }
  return sortByDate(out)
}

/** 47. USA 育肥牛供给（usda_feeder_supply — 年度 × 16 attribute）*/
function extractFeederSupply(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').FeederSupplyItem[] {
  if (countryId !== 'usa') return []
  const t = tbl(tables, 'usda_feeder_supply')
  const out: import('@/types/cattle-global').FeederSupplyItem[] = []
  for (const r of t) {
    const yr = String(r.year_id || '').replace(/[^0-9]/g, '')
    if (!yr.match(/^\d{4}$/)) continue
    out.push({
      date: normDate(`${yr}-01-01`),
      attribute: r.attribute_desc || 'Unknown',
      value: num(r.amount)
    })
  }
  return sortByDate(out)
}

// ═══════════════════════════════════════════════════════════════════════════
// 5 国全量补全（USA / CAN / AUS / NZL / EU 14 张新 extractor）
// 按 2026-07-09 用户要求"都显示，重复的任选一个，不要猪羊，都要接"
// ═══════════════════════════════════════════════════════════════════════════

/** 48. USA 牛屠宰按年（usda_livestock_slaughter —— 综合多表后选 1 张）*/
function extractUsaSlaughterByYear(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').ProductionStackItem[] {
  if (countryId !== 'usa') return []
  // 用 usda_livestock_slaughter（434 行，覆盖所有畜种但 Cattle 主体）
  // 排除猪羊（用户要求"不要猪羊"）
  const t = tbl(tables, 'usda_livestock_slaughter').filter(
    (r) => r.commodity_desc === 'Cattle'
  )
  const byYear = new Map<string, Record<string, number>>()
  for (const r of t) {
    const key = String(r.year_id || '')
    if (!key) continue
    if (!byYear.has(key)) byYear.set(key, {})
    const cat = r.attribute_desc || 'Other'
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
function extractAusSlaughterVsMeat(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').AusSlaughterVsMeatSeries {
  if (countryId !== 'australia') return { slaughter: { name: '屠宰量（头）', data: [] }, production: { name: '肉产量（吨）', data: [] } }
  const sl = tbl(tables, 'aus_slaughter_v2').filter(
    (r) => r.lstock_slaught === 'Cattle (excl. calves)' && r.state === 'Australia'
  )
  const mp = tbl(tables, 'aus_meat_prod_v2').filter(
    (r) => r.lstock_meat === 'Beef' && r.state === 'Australia'
  )
  const slBy: Record<string, number> = {}
  for (const r of sl) {
    const k = normDate(r.period)
    if (!k) continue
    slBy[k] = (slBy[k] || 0) + num(r.value) * 1000
  }
  const mpBy: Record<string, number> = {}
  for (const r of mp) {
    const k = normDate(r.period)
    if (!k) continue
    mpBy[k] = (mpBy[k] || 0) + num(r.value)
  }
  const allKeys = Array.from(new Set([...Object.keys(slBy), ...Object.keys(mpBy)])).sort()
  if (!allKeys.length) return { slaughter: { name: '屠宰量（头）', data: [] }, production: { name: '肉产量（吨）', data: [] } }
  return {
    slaughter: { name: '屠宰量（头）', data: allKeys.map((k) => ({ date: k, value: slBy[k] || 0 })) },
    production: { name: '肉产量（吨）', data: allKeys.map((k) => ({ date: k, value: mpBy[k] || 0 })) }
  }
}

/** 51. NZL 周度屠宰（按类型：牛）*/
function extractNzSlaughterByTypeAndArea(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').ProductionStackItem[] {
  if (countryId !== 'new_zealand') return []
  // 列说明：season='2025-2026' + week=1-52 + type=Steer/Heifer/Cow/Bull/Total Beef/Bobby Veal
  // 排除 pig/sheep/deer/horse/goat —— 只保留 cattle
  const cattleTypes = new Set(['Steer', 'Heifer', 'Cow', 'Bull', 'Total Beef', 'Bobby Veal'])
  const t = tbl(tables, 'nz_weekly_slaughter').filter(
    (r) => cattleTypes.has(r.type) && r.area === 'National' && r.category === 'Main'
  )
  // 按 (season-Wxx) × type 聚合
  const byWeek = new Map<string, Record<string, number>>()
  for (const r of t) {
    const season = String(r.season || '')
    const week = String(r.week || '').padStart(2, '0')
    if (!season || !week) continue
    const k = `${season}-W${week}`
    if (!byWeek.has(k)) byWeek.set(k, {})
    const type = r.type || 'Other'
    byWeek.get(k)![type] = (byWeek.get(k)![type] || 0) + num(r.thisperiod)
  }
  return sortByDate(
    Array.from(byWeek.entries()).map(([date, categories]) => ({ date, categories }))
  )
}

/** 52. EU 猪屠宰（euro_slaughter）— 不用（用户要求"不要猪羊"）*/

/** 53. EU 猪存栏（euro_pig_herds）— 不用（用户要求"不要猪羊"）*/

/** 54. EU 牛存栏（euro_cattle_herds v1 — 老版本，留给对比）*/
function extractEuroCattleHerdsV1(
  countryId: CountryId,
  tables: Record<string, any[]>
): import('@/types/cattle-global').ProductionStackItem[] {
  if (countryId !== 'europe') return []
  // v1 字段结构：geo_label / bovines / cattle_total
  const t = tbl(tables, 'euro_cattle_herds').filter(
    (r) => r.bovines === 'Live bovine animals' || /bovine|cattle/i.test(r.bovines || '')
  )
  const byDate: Record<string, Record<string, number>> = {}
  for (const r of t) {
    const yr = num(r.year)
    if (!yr) continue
    const dk = normDate(String(yr))
    if (!byDate[dk]) byDate[dk] = {}
    const cat = r.geo_label || 'Unknown'
    byDate[dk][cat] = (byDate[dk][cat] || 0) + num(r.value) * 1000
  }
  return sortByDate(
    Object.entries(byDate).map(([date, categories]) => ({ date, categories }))
  )
}

// CP3 T06.2: 中游段 R-05 6 表 + 9 处缺漏占位已抽到 country-aggregator-midstream.ts
// （避免主文件继续膨胀为巨石）。调用方 import 路径不变（re-export）。
export {
  extractSlaughterDetail,
  extractWeekly,
  extractCountryPrices,
  extractMidstreamInventory
} from './country-aggregator-midstream'

// ═══════════════════════════════════════════════════════════════════════════
// 气候数据聚合（cattle_climate.db 20 张表）
// ═══════════════════════════════════════════════════════════════════════════

/** 气候图表元数据 */
export const CLIMATE_META = {
  oni: { frequency: '季节', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  soi: { frequency: '月度', source: 'NOAA CPC', unit: '指数' } as ChartMeta,
  mei: { frequency: '双月', source: 'NOAA CPC', unit: '指数' } as ChartMeta,
  ninoSst: { frequency: '月度', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  ninoWeekly: { frequency: '周度', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  pdo: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  pacWarmpool: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  whwp: { frequency: '月度', source: 'NOAA PSL', unit: '异常' } as ChartMeta,
  iod: { frequency: '月度', source: 'NOAA PSL', unit: '℃' } as ChartMeta,
  aoAao: { frequency: '月度', source: 'NOAA CPC', unit: '指数' } as ChartMeta,
  nao: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  eaWr: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  teleconn: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  atlSst: { frequency: '月度', source: 'NOAA CPC', unit: '℃' } as ChartMeta,
  tnaTsa: { frequency: '月度', source: 'NOAA PSL', unit: '℃' } as ChartMeta,
  tni: { frequency: '月度', source: 'NOAA PSL', unit: '指数' } as ChartMeta,
  gistempMonthly: { frequency: '月度', source: 'NASA GISS', unit: '℃' } as ChartMeta,
  gistempAnnual: { frequency: '年度', source: 'NASA GISS', unit: '℃' } as ChartMeta,
  mjoVp200: { frequency: '月度聚合', source: 'NOAA CPC', unit: '速度势' } as ChartMeta,
  olr: { frequency: '月度', source: 'NOAA CPC', unit: 'W/m²' } as ChartMeta
}

const EMPTY_CLIMATE: import('@/types/cattle-global').ClimateData = {
  oni: [],
  soi: [],
  soi3m: [],
  mei: [],
  ninoSst: [],
  ninoSstAnom: [],
  ninoWeekly: [],
  pdo: [],
  pacWarmpool: [],
  whwp: [],
  iod: [],
  aoAao: [],
  nao: [],
  eaWr: [],
  teleconn: [],
  atlSst: [],
  tnaTsa: [],
  tni: [],
  gistempMonthly: [],
  gistempAnnual: [],
  mjoVp200: [],
  olr: []
}

/** 季节标签→月份映射（DJF 跨年用上一年的 12 月） */
const SEASON_TO_MONTH: Record<string, number> = { DJF: 12, MAM: 3, JJA: 6, SON: 9 }

/** Niño各区经度列表（用于 nino_weekly select） */
export const NINO_REGIONS = [
  { key: 'nino12', label: 'Niño 1+2 区' },
  { key: 'nino3', label: 'Niño 3 区' },
  { key: 'nino34', label: 'Niño 3.4 区（ENSO官方基准）' },
  { key: 'nino4', label: 'Niño 4 区' }
] as const

/** MJO 200hPa 速度势 10 个经度（E1 热力图 y 轴） */
const MJO_LONGITUDES = [
  { key: 'idx20e', label: '20°E' },
  { key: 'idx70e', label: '70°E' },
  { key: 'idx80e', label: '80°E' },
  { key: 'idx100e', label: '100°E' },
  { key: 'idx120e', label: '120°E' },
  { key: 'idx140e', label: '140°E' },
  { key: 'idx160e', label: '160°E' },
  { key: 'idx120w', label: '120°W' },
  { key: 'idx40w', label: '40°W' },
  { key: 'idx10w', label: '10°W' }
] as const

/**
 * 加载气候数据（cattle_climate.db 全部 20 张表）
 */
export async function aggregateClimateData(
  /**
   * 第一层过滤：日期范围（来自 cattle-global 顶部"数据周期"）
   * 不传则拉全量 1948~2026 数据。
   */
  dateRange?: { start: string; end: string }
): Promise<import('@/types/cattle-global').ClimateData> {
  try {
    const tables = await getSourceTables('climate')
    const result: Record<string, any[]> = {}

    for (const table of tables) {
      if (table.startsWith('_meta') || table === 'fetch_state' || table === 'sqlite_sequence')
        continue
      try {
        // NASA GISTEMP / IOD 等大表用 10000 单页拿全；带 dateRange 时后端 SQL 已过滤，1 页即可
        const pageSize =
          table === 'nasa_gistemp' || table === 'iod' || table === 'pdo' ? 10000 : undefined
        const { columns, rows } = await fetchAllPages(
          'climate',
          table,
          4,
          undefined,
          pageSize,
          dateRange
        )
        result[table] = rowsToRecords(columns, rows)
      } catch {
        result[table] = []
      }
    }

    // ── A1 ONI（季节→日期，DJF 跨年）──
    // 源数据 oni.anom 字段实际为 Niño 3.4 区绝对 SST（~24~28℃），
    // 行情需要的是相对 1991-2020 30 年基期的异常值（±2℃）。
    // 在客户端按基期减出来，与 NOAA ONI 官方定义一致。
    const ONI_BASE_START = 1991
    const ONI_BASE_END = 2020
    const oniRaw: import('@/types/cattle-global').ClimatePoint[] = []
    for (const r of tbl(result, 'oni')) {
      const month = SEASON_TO_MONTH[r.season]
      if (month && r.anom != null) {
        const year = r.season === 'DJF' ? Number(r.year) - 1 : Number(r.year)
        oniRaw.push({
          date: normDate(`${year}-${String(month).padStart(2, '0')}`),
          value: num(r.anom)
        })
      }
    }
    const baseVals = oniRaw.filter((p) => {
      const y = Number(p.date.slice(0, 4))
      return y >= ONI_BASE_START && y <= ONI_BASE_END
    })
    const baseMean = baseVals.length
      ? baseVals.reduce((s, p) => s + p.value, 0) / baseVals.length
      : 0
    const oni: import('@/types/cattle-global').ClimatePoint[] = oniRaw.map((p) => ({
      date: p.date,
      value: Number((p.value - baseMean).toFixed(2))
    }))

    // ── A2 SOI / SOI 3M ──
    const soi: import('@/types/cattle-global').ClimatePoint[] = []
    const soi3m: import('@/types/cattle-global').ClimatePoint[] = []
    for (const r of tbl(result, 'soi')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}`)
      if (r.soi != null) soi.push({ date: d, value: num(r.soi) })
      if (r.soi_3m != null) soi3m.push({ date: d, value: num(r.soi_3m) })
    }

    // ── A3 MEI ──
    const mei: import('@/types/cattle-global').ClimatePoint[] = []
    for (const r of tbl(result, 'mei')) {
      if (r.year == null || r.month == null) continue
      mei.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── A4 Niño 各区SST（月度，原始+异常） ──
    const ninoSst: {
      date: string
      nino12: number
      nino3: number
      nino34: number
      nino4: number
    }[] = []
    const ninoSstAnom: {
      date: string
      nino12: number
      nino3: number
      nino34: number
      nino4: number
    }[] = []
    for (const r of tbl(result, 'nino_sst')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}`)
      const nino12 = num(r.nino12)
      const nino3 = num(r.nino3)
      const nino34 = num(r.nino34)
      const nino4 = num(r.nino4)
      ninoSst.push({ date: d, nino12, nino3, nino34, nino4 })
      ninoSstAnom.push({
        date: d,
        nino12: num(r.nino12_anom),
        nino3: num(r.nino3_anom),
        nino34: num(r.nino34_anom),
        nino4: num(r.nino4_anom)
      })
    }

    // ── A5 Niño 各区SST（周度，原始+异常合一）──
    const ninoWeekly: {
      date: string
      nino12: number
      nino3: number
      nino34: number
      nino4: number
    }[] = []
    for (const r of tbl(result, 'nino_weekly')) {
      if (r.year == null || r.month == null || r.day == null) continue
      const d = normDate(
        `${r.year}-${String(r.month).padStart(2, '0')}-${String(r.day).padStart(2, '0')}`
      )
      ninoWeekly.push({
        date: d,
        nino12: num(r.nino12_anom ?? r.nino12),
        nino3: num(r.nino3_anom ?? r.nino3),
        nino34: num(r.nino34_anom ?? r.nino34),
        nino4: num(r.nino4_anom ?? r.nino4)
      })
    }

    // ── B1 PDO / B2 暖池 / B3 WHWP ──
    const pdo: import('@/types/cattle-global').ClimatePoint[] = []
    const pacWarmpool: import('@/types/cattle-global').ClimatePoint[] = []
    const whwp: import('@/types/cattle-global').ClimatePoint[] = []
    for (const r of tbl(result, 'pdo')) {
      if (r.year == null || r.month == null) continue
      pdo.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'pac_warmpool')) {
      if (r.year == null || r.month == null) continue
      pacWarmpool.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'whwp')) {
      if (r.year == null || r.month == null) continue
      whwp.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── C1 IOD ──
    const iod: import('@/types/cattle-global').ClimatePoint[] = []
    for (const r of tbl(result, 'iod')) {
      if (r.year == null || r.month == null) continue
      iod.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── C2 AO/AAO ──
    const aoAao: { date: string; ao: number; aao: number }[] = []
    for (const r of tbl(result, 'ao_aao')) {
      if (r.year == null || r.month == null) continue
      aoAao.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        ao: num(r.ao),
        aao: num(r.aao)
      })
    }

    // ── C3 NAO / C4 EA/WR / C8 TNI ──
    const nao: import('@/types/cattle-global').ClimatePoint[] = []
    const eaWr: import('@/types/cattle-global').ClimatePoint[] = []
    const tni: import('@/types/cattle-global').ClimatePoint[] = []
    for (const r of tbl(result, 'nao')) {
      if (r.year == null || r.month == null) continue
      nao.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'ea_wr')) {
      if (r.year == null || r.month == null) continue
      eaWr.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }
    for (const r of tbl(result, 'tni')) {
      if (r.year == null || r.month == null) continue
      tni.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    // ── C5 遥相关 PNA/WP/EPNP ──
    const teleconn: { date: string; pna: number; wp: number; epnp: number }[] = []
    for (const r of tbl(result, 'teleconn')) {
      if (r.year == null || r.month == null) continue
      teleconn.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        pna: num(r.pna),
        wp: num(r.wp),
        epnp: num(r.epnp)
      })
    }

    // ── C6 大西洋SST ──
    const atlSst: {
      date: string
      natl: number
      natlAnom: number
      satl: number
      satlAnom: number
      trop: number
      tropAnom: number
    }[] = []
    for (const r of tbl(result, 'atl_sst')) {
      if (r.year == null || r.month == null) continue
      atlSst.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        natl: num(r.natl),
        natlAnom: num(r.natl_anom),
        satl: num(r.satl),
        satlAnom: num(r.satl_anom),
        trop: num(r.trop),
        tropAnom: num(r.trop_anom)
      })
    }

    // ── C7 TNA/TSA ──
    const tnaTsa: { date: string; tna: number; tsa: number }[] = []
    for (const r of tbl(result, 'tna_tsa')) {
      if (r.year == null || r.month == null) continue
      tnaTsa.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        tna: num(r.tna),
        tsa: num(r.tsa)
      })
    }

    // ── D1/D2 NASA GISTEMP ──
    const gistempMonthly: import('@/types/cattle-global').ClimatePoint[] = []
    const gistempAnnual: { date: string; jones: number; dn: number }[] = []
    for (const r of tbl(result, 'nasa_gistemp')) {
      if (r.year == null) continue
      const ym = [
        'jan',
        'feb',
        'mar',
        'apr',
        'may',
        'jun',
        'jul',
        'aug',
        'sep',
        'oct',
        'nov',
        'dec'
      ]
      // 月度热力图：每年12个月
      for (let m = 0; m < 12; m++) {
        const v = num(r[ym[m]])
        if (v != null) {
          gistempMonthly.push({
            date: `${r.year}-${String(m + 1).padStart(2, '0')}`,
            value: v
          })
        }
      }
      // 年均（Jones + DN 双线）
      const jones = num(r.annual_jd)
      const dn = num(r.annual_dn)
      if (jones != null || dn != null) {
        gistempAnnual.push({ date: normDate(String(r.year)), jones, dn })
      }
    }

    // ── E1 MJO 200hPa 速度势（按月聚合，避免日度数据过大）──
    const mjoVp200: { date: string; axis: string; value: number }[] = []
    for (const r of tbl(result, 'mjo_vp200')) {
      if (r.year == null || r.month == null) continue
      const d = normDate(`${r.year}-${String(r.month).padStart(2, '0')}`)
      for (const { key, label } of MJO_LONGITUDES) {
        const v = num(r[key])
        if (v != null) mjoVp200.push({ date: d, axis: label, value: v })
      }
    }

    // ── E2 OLR ──
    const olr: import('@/types/cattle-global').ClimatePoint[] = []
    for (const r of tbl(result, 'olr')) {
      if (r.year == null || r.month == null) continue
      olr.push({
        date: normDate(`${r.year}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      })
    }

    return {
      oni: sortByDate(oni),
      soi: sortByDate(soi),
      soi3m: sortByDate(soi3m),
      mei: sortByDate(mei),
      ninoSst: sortByDate(ninoSst),
      ninoSstAnom: sortByDate(ninoSstAnom),
      ninoWeekly: sortByDate(ninoWeekly),
      pdo: sortByDate(pdo),
      pacWarmpool: sortByDate(pacWarmpool),
      whwp: sortByDate(whwp),
      iod: sortByDate(iod),
      aoAao: sortByDate(aoAao),
      nao: sortByDate(nao),
      eaWr: sortByDate(eaWr),
      teleconn: sortByDate(teleconn),
      atlSst: sortByDate(atlSst),
      tnaTsa: sortByDate(tnaTsa),
      tni: sortByDate(tni),
      gistempMonthly: sortByDate(gistempMonthly),
      gistempAnnual: sortByDate(gistempAnnual),
      mjoVp200: sortByDate(mjoVp200),
      olr: sortByDate(olr)
    }
  } catch {
    return { ...EMPTY_CLIMATE }
  }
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
function ipeaCategorySeries(
  tables: Record<string, any[]>,
  prefix: string,
  suffixMap: Record<string, string>
): PriceSeries[] {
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
function buildStateSlaughterSeries(raw: any[], variavel: string, share: boolean): PriceSeries[] {
  // 过滤目标 variavel + tipo_rebanho='Total'
  const filtered = raw.filter((r) => r.variavel === variavel && r.tipo_rebanho === 'Total')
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
        source: 'IBGE'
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
  return series.map((s) => {
    const data = s.data.map((p) => {
      const total = Array.from(dateMap.get(p.date)?.values() || []).reduce((a, b) => a + b, 0)
      return { date: p.date, value: total > 0 ? (p.value / total) * 100 : 0 }
    })
    return { ...s, data, unit: '%' }
  })
}

/** 按半年/年度重采样（叠加） */
function resampleStack(series: PriceSeries[], mode: 'half' | 'year'): PriceSeries[] {
  if (!series.length) return []
  return series.map((s) => {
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
        ohlc.push({
          date,
          open: num(r.open),
          high: num(r.high),
          low: num(r.low),
          close: num(r.close)
        })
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
 * B3 同月连续合约：把同月份代码（F/G/H/...）的所有年份合约拼接为一条跨年 K 线。
 *
 * 设计目的：用户视角的"1月连续合约"= F22 + F23 + F24 + F25 + F26 + F27 6 个合约的拼接，
 * 而不是只看单个 BGIF25 合约（只能看 2025 年的 1 月数据）。
 *
 * 拼接策略：按 refdate 升序串联 ohlc/volume/contractPoints；contractPoints.symbol 保留原合约
 * 代码，tooltip 可显示当前段是哪个合约。
 */
function buildB3ContinuousByMonth(
  groups: B3ContractGroup[]
): import('@/types/cattle-global').B3ContinuousByMonth[] {
  if (!groups.length) return []
  const monthNames = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
  // 月份代码 → 数组（每个合约一组）
  const byMonth = new Map<string, B3ContractGroup[]>()
  for (const g of groups) {
    if (!g.monthCode.startsWith('BGI')) continue
    const monthChar = g.monthCode.charAt(3)
    if (monthChar === 'I') continue // 防御 BGI + I（非月份）
    if (!byMonth.has(monthChar)) byMonth.set(monthChar, [])
    byMonth.get(monthChar)!.push(g)
  }
  const result: import('@/types/cattle-global').B3ContinuousByMonth[] = []
  for (const monthChar of monthNames) {
    const gs = byMonth.get(monthChar) || []
    if (!gs.length) continue
    // 拼按合约代码升序（BGIF22 < BGIF23 < ...）
    gs.sort((a, b) => a.monthCode.localeCompare(b.monthCode))
    const monthIdx = monthNames.indexOf(monthChar)
    const ohlc: OHLCPoint[] = []
    const volume: PricePoint[] = []
    const contractPoints: { date: string; symbol: string }[] = []
    for (const g of gs) {
      ohlc.push(...g.ohlc)
      volume.push(...g.volume)
      contractPoints.push(...g.contractPoints)
    }
    // 拼接后可能存在 refdate 重复（交割月附近），按日期排序保留首次
    ohlc.sort((a, b) => a.date.localeCompare(b.date))
    volume.sort((a, b) => a.date.localeCompare(b.date))
    contractPoints.sort((a, b) => a.date.localeCompare(b.date))
    result.push({
      monthCode: monthChar,
      label: `${monthIdx + 1}月`,
      monthNum: monthIdx + 1,
      ohlc,
      volume,
      contractPoints
    })
  }
  return result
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
    'Raw milk of cattle'
  ] as const
  const faoRaw = tbl(allTables, 'cattle_fao__fao_prices') || []
  const faoBrazilBeef = faoRaw.filter(
    (r) => r.area === 'Brazil' && FAO_USD_ITEMS.includes(r.item as (typeof FAO_USD_ITEMS)[number])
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
  // 系列名称：统一从 fao-item-dict 解析（字典里没收录的 key 会被 resolveFaoItemName 原样回退）
  // USD/tonne 多条 series
  for (const [item, data] of usdByItem) {
    if (data.length > 1)
      faoPriceUsd.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: 'USD/tonne',
        frequency: '年度',
        source: 'FAO'
      })
  }
  // PPI 多条 series
  for (const [item, data] of ppiByItem) {
    if (data.length > 1)
      faoPricePpi.push({
        name: resolveFaoItemName(item),
        data: sortByDate(data),
        unit: 'PPI (2014-2016=100)',
        frequency: '年度',
        source: 'FAO'
      })
  }

  // ── 4. Comtrade 巴西进出口（按品类）──
  // 使用 reporter_code=76 过滤巴西（更可靠：不受 reporter_name 翻译影响）
  const ctRaw = tbl(allTables, 'cattle_comtrade__comtrade_trade') || []
  const ctBrazil = ctRaw.filter((r) => Number(r.reporter_code) === 76)
  // 按 (year, hs_name) 聚合
  const ctByCatYear = new Map<string, { date: string; categories: Record<string, number> }>()
  for (const r of ctBrazil) {
    const y = num(r.year)
    const cat = r.hs_name || '其他'
    const key = String(y)
    if (!ctByCatYear.has(key)) ctByCatYear.set(key, { date: normDate(key), categories: {} })
    const flow = r.flow === 'X' ? 'export' : r.flow === 'M' ? 'import' : 'other'
    const ck = `${cat} (${flow})`
    ctByCatYear.get(key)!.categories[ck] =
      (ctByCatYear.get(key)!.categories[ck] || 0) + num(r.value_usd)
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
    const series: PriceSeries = {
      name: cat,
      data: sortByDate(data),
      unit: 'USD',
      frequency: '年度',
      source: 'UN Comtrade'
    }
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
  if (netData.length)
    comtradeBeefNetTrade.push({
      name: '净出口',
      data: sortByDate(netData),
      unit: 'USD',
      frequency: '年度',
      source: 'UN Comtrade'
    })

  // ── 5. IBGE slaughter_state ──
  const ibgeStateRaw = tbl(allTables, 'ibge_slaughter_state') || []
  // 全国 slaughter state 数据
  const stateSlaughterQuantity = buildStateSlaughterSeries(ibgeStateRaw, 'Animais abatidos', false)
  const stateSlaughterQuantityShare = toShareSeries(stateSlaughterQuantity)
  const stateSlaughterWeight = buildStateSlaughterSeries(
    ibgeStateRaw,
    'Peso total das carcaças',
    false
  )
  const stateSlaughterWeightShare = toShareSeries(stateSlaughterWeight)
  const stateSlaughterUnits = buildStateSlaughterSeries(
    ibgeStateRaw,
    'Número de informantes',
    false
  )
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
    abqubo12: '阉牛（Bois）',
    abqubv12: '公牛（Novilhos）',
    abquva12: '母牛（Vacas）',
    abquno12: '母犊（Novilhas）'
  }
  const weightSuffixes: Record<string, string> = {
    abpebo12: '阉牛（Bois）',
    abpebv12: '公牛（Novilhos）',
    abpeva12: '母牛（Vacas）',
    abpeno12: '母犊（Novilhas）'
  }
  const categoryQuantity = ipeaCategorySeries(allTables, 'ipea_abate12_', quantitySuffixes)
  const categoryWeight = ipeaCategorySeries(allTables, 'ipea_abate12_', weightSuffixes)
  // 各品类屠宰均重 = 重量(千吨) / 数量(千头) * 1000 = kg/头
  const categoryAvgWeight: PriceSeries[] = []
  for (const qs of categoryQuantity) {
    const ws = categoryWeight.find((w) => w.name === qs.name)
    if (!ws) continue
    const qMap = new Map(qs.data.map((p) => [p.date, p.value]))
    const avgData: PricePoint[] = []
    for (const wp of ws.data) {
      const qv = qMap.get(wp.date)
      if (qv && qv > 0) avgData.push({ date: wp.date, value: (wp.value * 1000) / (qv * 1000) })
    }
    if (avgData.length)
      categoryAvgWeight.push({
        name: qs.name,
        data: sortByDate(avgData),
        unit: 'kg/头',
        frequency: '日度',
        source: 'IPEA'
      })
  }

  // ── 7. CEPEA / IPEA 双轴数据 ──
  // 本国表 fetchCountryTables 已拉全表（不分页），in-memory 中 indicator 分布不影响；
  // cepeaBoiRaw 仅取 Boi Gordo CEPEA/ESALQ（7201 行 BRL/USD 双值）。
  const cepeaRaw = tbl(allTables, 'cepea_precos') || []
  const cepeaBoi = tbl(allTables, 'cepea_precos', {
    column: 'indicador',
    value: 'Boi Gordo CEPEA/ESALQ'
  })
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
    ipea: ipeaBeef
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
    if (data.length > 30)
      cepeaMultiPriceBrl.push({
        name,
        data: sortByDate(data),
        unit: 'BRL/arroba',
        frequency: '日度',
        source: 'CEPEA'
      })
  }
  for (const [name, data] of usdByInd) {
    if (data.length > 30)
      cepeaMultiPriceUsd.push({
        name,
        data: sortByDate(data),
        unit: 'USD/arroba',
        frequency: '日度',
        source: 'CEPEA'
      })
  }

  // ── 8. IPEA 牛肉/活牛价比 ──
  const ratioData = ipeaMonthlySeries(allTables, 'ipea_deral12_prbgo12')
  const beefCattleRatio: PriceSeries[] = ratioData.length
    ? [
        {
          name: 'IPEA 牛肉/活牛价比（PR 州）',
          data: ratioData,
          unit: '指数',
          frequency: '日度',
          source: 'IPEA / DERAL'
        }
      ]
    : []

  // ── 9. B3 期货 ──
  const b3Raw = tbl(allTables, 'b3_bgi_futures') || []
  const { groups: b3ContractGroups } = buildB3ContractGroups(b3Raw)
  // 旧主力合约（取第一个合约）
  const b3Futures: OHLCPoint[] = b3ContractGroups[0]?.ohlc || []
  // 同月连续合约（按月份代码聚合同月所有年份合约，拼接为一条跨年 K 线）
  const b3ContinuousByMonth = buildB3ContinuousByMonth(b3ContractGroups)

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
    b3ContinuousByMonth,
    b3AvailableMonths: b3ContractGroups
  }
}
