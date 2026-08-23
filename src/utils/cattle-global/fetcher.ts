/**
 * 数据获取层
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 * 提供 COUNTRY_DB_MAP / CROSS_SOURCE_FILTERS / COUNTRY_META_MAP 常量
 * 以及 fetchAllPages / fetchCountryTables / fetchCrossSourceData 函数。
 */

import type { CountryId, ChartMeta } from '@/types/cattle-global'
import { applyCleaning } from './data-cleaner'
import {
  getSourceTables,
  getTableData,
  DEPRECATED_SOURCES,
  sampleEuropeBeefProdYearly
} from '@/api/market/cattle-global'
import { LARGE_TABLE_SAMPLE, MLA_PENDING_CROSS_SOURCE } from './country-aggregator-midstream'
import { rowsToRecords } from './helpers'

// ── 全局跳过名单 ──
//
// 以下表无有效数值数据，拉取后不会被任何 extractor 使用，仅为浪费带宽和内存：
//   1. USDA 原始标签表 (table_id/row_type/value/row_hash schema) — 仅含 HTML 行列标签文本，无数值
//   2. 空表 (0 行或全 NULL)
//   3. 字典/查找表 (indicator_id→indicator_desc 映射，非时间序列)
//   4. 遗留重复表 (已被 mla_report* 系列取代的旧 report* 表)
//   5. 非 cattle 数据表 (如羊类屠宰)
//   6. 系统/备份表 (_downloaded_files, fetch_state_v1_backup 等)

export const SKIP_TABLES: ReadonlySet<string> = new Set([
  // ── USA: USDA 原始标签表（仅含 HTML 行列标签，无数值数据）──
  'usda_cattle_all_inventory',
  'usda_cattle_calf_crop',
  'usda_cattle_cows',
  'usda_cattle_heifers',
  'usda_cattle_inshipments',
  'usda_cattle_inventory',
  'usda_cattle_marketings',
  'usda_cattle_operations',
  'usda_cattle_steers',
  'usda_slaughter_avg_dressed_weight',
  'usda_slaughter_avg_live_weight',
  'usda_slaughter_cattle_commercial',
  'usda_slaughter_cattle_fi',
  'usda_slaughter_red_meat_prod',
  'usda_slaughter_red_meat_prod_state',
  // ── USA: 空表 / 系统表 / 非牛类 ──
  'fas_gats_beef_trade', // MacroSection.vue 直接通过 getTableData('fas_gats', ...) 独立获取，不走 country table 路径
  '_downloaded_files', // 系统下载记录
  // ── USA: 非牛类表（乳业/猪/羊/作物）──
  'usda_dairy_annual', // 乳业年度数据（非牛类）
  'usda_dairy_cows_state', // 乳业奶牛分州数据（非牛类）
  'usda_dairy_milk_prod', // 乳业牛奶产量（非牛类）
  'usda_dairy_milk_supply', // 乳业牛奶供应（非牛类）
  'usda_dairy_product_supply', // 乳业产品供应（非牛类）
  'usda_dairy_situation', // 乳业形势（非牛类）
  'usda_slaughter_hogs_fi', // 猪屠宰（非牛类）
  'usda_slaughter_sheep_fi', // 羊屠宰（非牛类）
  'usda_slaughter_calves_commercial', // 犊牛商业屠宰（非成年牛类）
  'usda_slaughter_red_meat_comm', // 红肉商业屠宰汇总（含猪/羊，非纯牛类）
  'usda_slaughter_pct_change', // 屠宰百分比变化（含多物种，非纯牛类）
  'ers_feed_grains', // 饲料谷物数据（非牛类）
  'nass_crop_progress', // 作物生长进度（非牛类）

  // ── Canada: 空表 ──
  'aafc_supply_glance', // 0 行

  // ── Europe: 空表 / v1 遗留表（已被 v2 取代，v1 表已从数据库删除）──
  'euro_pig_herds', // v1: schema 损坏（同上），猪类非牛类

  // ── MLA: 字典 / 空 / 遗留重复表 ──
  'mla_indicators', // 19 行字典 (indicator_id→indicator_desc)
  'mla_saleyard_prices', // 0 行
  'mla_saleyards', // 107 行字典 (saleyard_id→name)
  'mla_reports_index', // 13 行字典
  'indicators', // 0 行 (旧字典)
  'reports_index', // 0 行 (旧字典)
  'saleyards', // 0 行 (旧字典)
  'fetch_state_v1_backup', // 5300 行系统备份
  'fetch_state_v2', // 19 行系统状态
  'report1_exports', // 遗留：已被 mla_report1_exports 取代
  'report2_herd', // 遗留：含羊/猪/奶牛混合数据
  'report3_slaughter_prod', // 遗留：已被 mla_report3_slaughter_prod 取代
  'report4_saleyard_arrivals', // 遗留：已被 mla_report4_yardings 取代
  'report7_global_prices', // 遗留：已被 mla_report7_global_cattle 取代
  'report8_us_domestic', // 遗留：已被 mla_report8_us_domestic 取代
  'report9_us_import', // 遗留：已被 mla_report9_us_import 取代

  // ── Argentina: 空表（旧 schema，已被 magyp_* 系列取代）──
  'cattle_price',
  'cattle_slaughter',
  'industry_indicators',
  'monthly_summary',

  // ── Uruguay: 标签表 / 元数据 / 非牛类 ──
  'inac_annual_slaughter_tabla_din_mica_1', // col/col_1..col_24 标签
  'inac_annual_slaughter_tabla_din_mica_2', // col/col_1..col_14 标签
  'inac_monthly_slaughter_tabla_din_mica_1', // col/col_1..col_15 标签
  'inac_monthly_slaughter_tabla_din_mica_2', // col/col_1..col_15 标签
  'inac_monthly_weights_tabla_din_mica', // col/col_1..col_3 标签
  'inac_weekly_dressing_grafico', // row_label/value_1..value_5 标签
  'inac_precios_meta', // 1 行元数据
  'inac_weekly_slaughter_ovinos' // 羊类屠宰（非牛）
])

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
  // ── 6 国：COMTRADE 覆盖中（2026-07-31 扩展爬虫 TARGETS）──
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
    }
    // 注意：本国数据由 fetchCountryTables 统一拉取 japan_production / japan_imports 表，
    // 无需在 CROSS_SOURCE_FILTERS 中重复配置。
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
    slaughter: { frequency: '周度→月度聚合', source: 'AAFC Federal Slaughter', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '半年度', source: 'StatCan', unit: '头' },
    production: { frequency: '年度', source: 'StatCan supply', unit: '头' },
    trade: { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  },
  australia: {
    price: { frequency: '月度', source: 'ABS', unit: '指数' },
    slaughter: { frequency: '季度', source: 'ABS', unit: '头' },
    futures: { frequency: '日度', source: 'B3交易所', unit: 'BRL/arroba' },
    inventory: { frequency: '季度', source: 'ABS', unit: '头' },
    production: { frequency: '季度', source: 'ABS', unit: '吨' },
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
    slaughter: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    production: { frequency: '年度', source: 'FAOSTAT', unit: '吨' },
    trade: { frequency: '月度', source: 'COMTRADE', unit: '吨' }
  },
  paraguay: {
    price: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    slaughter: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    production: { frequency: '年度', source: 'FAOSTAT', unit: '吨' },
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
    slaughter: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    production: { frequency: '年度', source: 'FAOSTAT', unit: '吨' },
    trade: { frequency: '月度', source: 'COMTRADE', unit: '吨' }
  },
  south_africa: {
    price: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    slaughter: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    futures: { frequency: '月度', source: 'COMTRADE', unit: '吨' },
    inventory: { frequency: '年度', source: 'FAOSTAT', unit: '头' },
    production: { frequency: '年度', source: 'FAOSTAT', unit: '吨' },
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
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  rows: any[][]
  truncated: boolean
  totalExpected: number
}> {
  let page = 1
  // 默认：跨国源带 filter 10000，否则 500；本国表无 filter 但要 pageSizeOverride 10000
  const defaultPageSize = filter ? 10000 : 500
  const pageSize = pageSizeOverride ?? defaultPageSize
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  let allRows: any[][] = []
  let columns: { name: string; type: string }[] = []
  let total = 0
  let effectiveMaxPages = 0 // 动态计算，首轮后确定

  do {
    const queryResult = await getTableData(source, table, page, pageSize, filter, dateRange)
    columns = queryResult.columns
    allRows = allRows.concat(queryResult.rows)
    total = queryResult.total
    // 第一页后动态计算所需页数（避免 filter 固定单页截断跨国源大表）
    if (page === 1) {
      if (pageSizeOverride != null && pageSizeOverride >= 50000) {
        effectiveMaxPages = 8 // 对齐后端 MAX_PAGE=8
      } else {
        effectiveMaxPages = Math.ceil(total / pageSize)
      }
      // 上限保护：不超过 maxPages（本国表）或硬上限 8
      if (!pageSizeOverride || pageSizeOverride < 50000) {
        effectiveMaxPages = Math.min(effectiveMaxPages, maxPages)
      }
    }
    page++
  } while (allRows.length < total && allRows.length > 0 && page <= effectiveMaxPages)

  const truncated = allRows.length < total

  // 跨国源分页截断诊断
  const totalExpected = effectiveMaxPages * defaultPageSize
  if (totalExpected < total && effectiveMaxPages < Math.ceil(total / defaultPageSize)) {
    console.warn(
      `[fetchAllPages] 截断警告: ${table} total=${total} pageSize=${defaultPageSize} ` +
        `effectiveMaxPages=${effectiveMaxPages} fetched=${allRows.length} expected=${totalExpected}`
    )
  } else if (table === 'us_pdsi_state' || table === 'fao_prices') {
    // eslint-disable-next-line no-console
    console.log(
      `[fetchAllPages] ${table}: total=${total} pageSize=${defaultPageSize} ` +
        `effectiveMaxPages=${effectiveMaxPages} fetched=${allRows.length}`
    )
  }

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
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): Promise<{ data: Record<string, any[]>; warnings: string[] }> {
  const dbName = COUNTRY_DB_MAP[countryId]
  const tables = await getSourceTables(dbName)
  const warnings: string[] = []
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

  // CP2: 欧盟牛肉产量按年聚合（规避 euro_meat_prod 采样截断导致近年归零）
  // euro_meat_prod 为 515k 行大表，原 2000 行采样按 rowid 截断，牛肉总计行散布全表，
  // 造成 1971-2025 产量在 upstream 产量趋势图中整条为 0。此处改用 DB 层按年 SUM 聚合，
  // 返回约 63 行（1964-2026）EU27 汇总，写入独立 key 供 extractSlaughterProduction 使用。
  if (countryId === 'europe') {
    try {
      const resp = await sampleEuropeBeefProdYearly()
      const records = resp.data ?? []
      result['euro_beef_prod_yearly'] = applyCleaning(dbName, 'euro_meat_prod', records)
    } catch (e) {
      warnings.push(`欧盟牛肉产量按年聚合失败: ${String(e)}`)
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
      // 跳过标签表 / 空表 / 字典表 / 遗留重复表 / 非牛类表 / v1 遗留表
      if (SKIP_TABLES.has(table)) continue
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
          // 跳过 MLA 字典 / 空 / 遗留重复表
          if (SKIP_TABLES.has(table)) continue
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

// ── 获取跨国数据源中属于该国的数据 ──
// D3 修复：使用 Promise.allSettled 替代逐个 try-catch，返回 errors 数组

export async function fetchCrossSourceData(
  countryId: CountryId
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): Promise<{ data: Record<string, any[]>; errors: string[] }> {
  const filters = CROSS_SOURCE_FILTERS[countryId] || []
  const errors: string[] = []
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
      // column: null 时 opts=undefined（falsy），避免触发 effectiveMaxPages=1 单页限制
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const opts: any = filter.column ? { column: filter.column, value: filter.value } : undefined
      // 无 filter 跨国源 pageSize 提升到 10000（如 climate us_pdsi_state 23,670 行 > 默认 4×500=2000）
      const pageSizeOverride = filter.column ? undefined : 10000
      const { columns, rows } = await fetchAllPages(
        filter.sourceDb,
        filter.tableName,
        4,
        opts,
        pageSizeOverride
      )
      // 跨国源分页截断诊断
      // eslint-disable-next-line no-console
      console.log(
        `[fetchCrossSourceData] ${filter.sourceDb}/${filter.tableName} ` +
          `fetched=${rows.length} maxPages=4 pageSizeOverride=${pageSizeOverride} hasFilter=${!!filter.column}`
      )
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
