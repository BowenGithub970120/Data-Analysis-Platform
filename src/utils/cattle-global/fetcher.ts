/**
 * 数据获取层
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 * 提供 COUNTRY_DB_MAP / CROSS_SOURCE_FILTERS / COUNTRY_META_MAP 常量
 * 以及 fetchAllPages / fetchCountryTables / fetchCrossSourceData 函数。
 */

import type { CountryId, ChartMeta } from '@/types/cattle-global'
import { applyCleaning } from './data-cleaner'
import { getSourceTables, getTableData, DEPRECATED_SOURCES } from '@/api/market/cattle-global'
import { LARGE_TABLE_SAMPLE, MLA_PENDING_CROSS_SOURCE } from './country-aggregator-midstream'
import { rowsToRecords } from './helpers'

// ── 国家到后端 source_name 的映射（不含 cattle_ 前缀）──

export const COUNTRY_DB_MAP: Record<CountryId, string> = {
  brazil: 'brazil',
  argentina: 'argentina',
  uruguay: 'uruguay',
  usa: 'usa',
  canada: 'canada',
  australia: 'australia',
  new_zealand: 'new_zealand',
  europe: 'europe',
  mexico: 'mexico',
  paraguay: 'paraguay',
  japan: 'japan',
  korea: 'korea',
  south_africa: 'south_africa',
  uk: 'uk'
}

// ── 跨国源过滤配置 ──
//
// CROSS_SOURCE_FILTERS 过滤值由后端数据库内容决定，与前端 UI 显示无关。
// reporter_name 等字段的值来自数据源原始数据（如 COMTRADE 用中文国名、FAO 用英文国名），
// 欧洲在 COMTRADE 中使用 'EU27' 标识。
// 这些值仅用于后端 SQL WHERE 过滤，不参与前端展示逻辑。

export interface CrossSourceFilter {
  sourceDb: string
  tableName: string
  column: string | null
  value: string | null
}

export const CROSS_SOURCE_FILTERS: Record<CountryId, CrossSourceFilter[]> = {
  brazil: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '巴西' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '巴西'
    },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Brazil' }
  ],
  argentina: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '阿根廷' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '阿根廷'
    },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Argentina' }
  ],
  uruguay: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '乌拉圭' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '乌拉圭'
    },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Uruguay' }
  ],
  usa: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '美国' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '美国'
    },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'United States of America' },
    // 全量拉取（无过滤条件）
    { sourceDb: 'climate', tableName: 'us_pdsi_state', column: null, value: null }
  ],
  canada: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '加拿大' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '加拿大'
    },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Canada' }
  ],
  australia: [
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade',
      column: 'reporter_name',
      value: '澳大利亚'
    },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '澳大利亚'
    },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'Australia' }
  ],
  new_zealand: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '新西兰' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '新西兰'
    },
    { sourceDb: 'fao', tableName: 'fao_prices', column: 'area', value: 'New Zealand' }
  ],
  europe: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: 'EU27' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: 'EU27'
    }
  ],
  mexico: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '墨西哥' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '墨西哥'
    }
  ],
  paraguay: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '巴拉圭' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '巴拉圭'
    }
  ],
  japan: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '日本' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '日本'
    },
    // e-Stat 本国采集表（japan_estat_* 表在 cattle_japan.db 中）
    { sourceDb: 'japan', tableName: 'japan_estat_slaughter', column: 'area', value: '全国' },
    { sourceDb: 'japan', tableName: 'japan_estat_production', column: 'area', value: '全国' },
    { sourceDb: 'japan', tableName: 'japan_estat_price', column: 'area', value: '全国' },
    { sourceDb: 'japan', tableName: 'japan_estat_inventory', column: 'area', value: '全国' },
    { sourceDb: 'japan', tableName: 'japan_estat_trade', column: 'flow', value: 'import' }
  ],
  korea: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '韩国' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '韩国'
    }
  ],
  south_africa: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '南非' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '南非'
    }
  ],
  uk: [
    { sourceDb: 'comtrade', tableName: 'comtrade_trade', column: 'reporter_name', value: '英国' },
    {
      sourceDb: 'comtrade',
      tableName: 'comtrade_trade_by_partner',
      column: 'reporter_name',
      value: '英国'
    }
  ]
}

// ── 各国家各指标的 ChartMeta 映射 ──

export interface CountryMetaSet {
  price: ChartMeta
  slaughter: ChartMeta
  futures: ChartMeta
  /** 存栏元数据。乌拉圭无存栏数据源，故为可选键（不虚假宣称有 INAC 存栏） */
  inventory?: ChartMeta
  production: ChartMeta
  trade: ChartMeta
}

export const COUNTRY_META_MAP: Record<CountryId, CountryMetaSet> = {
  brazil: {
    price: { frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' },
    slaughter: { frequency: '月度', source: 'IPEA', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'IBGE', unit: '头' },
    production: { frequency: '年度', source: 'IBGE', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  argentina: {
    price: { frequency: '月度', source: 'MAGyP', unit: 'ARS/kg' },
    slaughter: { frequency: '月度', source: 'MAGyP', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'MAGyP', unit: '头' },
    production: { frequency: '年度', source: 'MAGyP', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  uruguay: {
    price: { frequency: '月度', source: 'INAC', unit: 'USD/kg' },
    slaughter: { frequency: '月度', source: 'INAC', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    production: { frequency: '年度', source: 'INAC', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  usa: {
    price: { frequency: '月度', source: 'USDA NASS', unit: 'USD/cwt' },
    slaughter: { frequency: '年度', source: 'USDA', unit: '吨' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'USDA NASS', unit: '头' },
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
    inventory: { frequency: '年度', source: 'MLA', unit: '头' },
    production: { frequency: '年度', source: 'MLA', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  new_zealand: {
    price: { frequency: '年度', source: 'NZ Statistics', unit: '头' },
    slaughter: { frequency: '年度', source: 'NZ Statistics', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'NZ Statistics', unit: '头' },
    production: { frequency: '年度', source: 'NZ Statistics', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  europe: {
    price: { frequency: '年度', source: 'Eurostat', unit: '吨' },
    slaughter: { frequency: '年度', source: 'Eurostat', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '年度', source: 'Eurostat', unit: '头' },
    production: { frequency: '年度', source: 'Eurostat', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  mexico: {
    price: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    slaughter: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    production: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    trade: { frequency: '月度', source: 'COMTRADE', unit: '吨' }
  },
  paraguay: {
    price: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    slaughter: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    production: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    trade: { frequency: '月度', source: 'COMTRADE', unit: '吨' }
  },
  japan: {
    price: { frequency: '月度', source: 'MAFF/e-Stat', unit: 'JPY/kg' },
    slaughter: { frequency: '月度', source: 'MAFF/e-Stat', unit: '头' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '年度', source: 'MAFF/e-Stat', unit: '头' },
    production: { frequency: '月度', source: 'MAFF/e-Stat', unit: '吨' },
    trade: { frequency: '月度', source: 'COMTRADE/e-Stat', unit: '吨' }
  },
  korea: {
    price: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    slaughter: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    production: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    trade: { frequency: '月度', source: 'COMTRADE', unit: '吨' }
  },
  south_africa: {
    price: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    slaughter: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    production: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    trade: { frequency: '月度', source: 'COMTRADE', unit: '吨' }
  },
  uk: {
    price: { frequency: '周度', source: 'AHDB/ONS', unit: 'GBP/kg' },
    slaughter: { frequency: '月度', source: 'DEFRA', unit: '头' },
    futures: { frequency: '日度', source: 'ICE', unit: 'GBP/kg' },
    inventory: { frequency: '年度', source: 'DEFRA', unit: '头' },
    production: { frequency: '月度', source: 'DEFRA', unit: '吨' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  }
}

// ── 获取表数据（带清洗，智能分页：最多4页=2000行，避免大表性能问题）──
// D2 修复：返回 truncated 和 totalExpected 字段，标识数据是否被截断

export async function fetchAllPages(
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
  const effectiveMaxPages = filter
    ? 1
    : pageSizeOverride != null && pageSizeOverride >= 50000
      ? 8 // 对齐后端 MAX_PAGE=8，避免请求第 9 页被拒
      : maxPages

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

export async function fetchCountryTables(
  countryId: CountryId,
  /**
   * 日期范围过滤（YYYY-MM-DD）。传给后端 SQL WHERE date >= ? AND date <= ?，
   * 避免全量拉取后 pageSize 截断导致丢失最新数据。
   */
  dateRange?: { start: string; end: string }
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
      // 跳过 schema 异常表：euro_cattle_herds (unit/animals/month/geo 100% NULL)
      // 数据是 euro_cattle_herds_v2 的旧备份，已被 v2 取代
      if (table === 'euro_cattle_herds' || table === 'euro_pig_herds') {
        continue
      }
      // CP2 T05: 4 个大表已走采样，跳过分页
      if (LARGE_TABLE_SAMPLE[table]) continue
      // 本国大表（cepea_precos 35k / b3_bgi_futures 11k）走 pageSize=50000 单页拉全
      // pageSizeOverride=50000 同时触发 effectiveMaxPages=8（对齐后端 MAX_PAGE=8）
      // dateRange 传给后端 SQL 过滤，避免大表截断丢失最新数据
      const { columns, rows, truncated, totalExpected } = await fetchAllPages(
        dbName,
        table,
        4,
        undefined,
        50000,
        dateRange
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

  // ── P2: Australia 额外拉取 MLA 12 张表（cattle_mla.db）──
  if (countryId === 'australia') {
    try {
      const mlaTables = await getSourceTables('mla')
      for (const table of mlaTables) {
        try {
          if (
            table.startsWith('_meta') ||
            table === 'fetch_state' ||
            table === 'import_log' ||
            table === 'sqlite_sequence'
          ) {
            continue
          }
          const { columns, rows, truncated, totalExpected } = await fetchAllPages(
            'mla',
            table,
            4,
            undefined,
            50000,
            dateRange
          )
          if (truncated) {
            warnings.push(`MLA 表 ${table} 数据已截断，仅显示 ${rows.length}/${totalExpected} 行`)
          }
          const records = rowsToRecords(columns, rows)
          const cleaned = applyCleaning('mla', table, records)
          result[`mla__${table}`] = cleaned
        } catch {
          result[`mla__${table}`] = []
        }
      }
    } catch {
      warnings.push('MLA 数据源加载失败')
    }
  }

  return { data: result, warnings }
}

/**
 * 跨库精确拉取单张对比表（用于阿根廷 tab 跨国对比：各国数据分散在各自 DB）。
 * 复用同文件已有的 getSourceTables / fetchAllPages / rowsToRecords / applyCleaning。
 */
export async function fetchComparisonTable(
  dbName: string,
  tableName: string,
  dateRange?: { start: string; end: string }
): Promise<any[]> {
  try {
    const tables = await getSourceTables(dbName)
    if (!tables.includes(tableName)) return []
    const { columns, rows } = await fetchAllPages(dbName, tableName, 4, undefined, 50000, dateRange)
    const records = rowsToRecords(columns, rows)
    return applyCleaning(dbName, tableName, records)
  } catch {
    return []
  }
}

// ── 获取跨国数据源中属于该国的数据 ──
// D3 修复：使用 Promise.allSettled 替代逐个 try-catch，返回 errors 数组

export async function fetchCrossSourceData(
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
      // 跨国源按列等值过滤，无过滤条件时全量拉取
      const opts: any = filter.column ? { column: filter.column, value: filter.value } : {}
      const { columns, rows } = await fetchAllPages(filter.sourceDb, filter.tableName, 4, opts)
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
