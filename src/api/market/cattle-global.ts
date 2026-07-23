/**
 * Cattle Global 数据查询 API 层
 * ==============================
 * 封装 Cattle Global DDD API（/api/v1/cattle-global/*）的数据查询接口。
 *
 * 使用项目现有的 createRawApi 模式（与 macro-data.ts、crawler-manage.ts 一致），
 * 通过 authFetch 自动携带 JWT、401 重试、refreshSession 兜底。
 *
 * 端点映射：
 *   GET  /sources                              → getSources()
 *   GET  /sources/:source/tables               → getSourceTables()
 *   GET  /schema/:source/:table                → getTableSchema()
 *   GET  /data/:source/:table?page=&page_size= → getTableData()
 *   POST /fetch/:source                        → fetchSource()
 *   POST /fetch-all                            → fetchAllSources()
 */

import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import {
  COUNTRY_IDS,
  CLIMATE_SOURCES,
  ORG_SOURCES,
  EXTENDED_COUNTRY_SOURCES,
  ALL_CATTLE_SOURCES
} from '@/types/cattle-global'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

// ── API 路径常量（单一真相来源） ──────────────────────────────────────────────

const API = {
  SOURCES: '/sources',
  SOURCE_TABLES: (source: string) => `/sources/${source}`,
  TABLE_SCHEMA: (source: string, table: string) => `/schema/${source}/${table}`,
  TABLE_DATA: (source: string, table: string) => `/data/${source}/${table}`,
  FETCH: (source: string) => `/fetch/${source}`,
  FETCH_ALL: '/fetch-all',
  CROSS_SOURCE: (sourceDb: string, tableName: string) => `/cross-source/${sourceDb}/${tableName}`,
  COLD_STORAGE: '/cold-storage/',
  CFTC_COT: '/climate/cftc-cot',
  NASS_CROP: '/climate/nass-crop',
  PDSI: '/climate/pdsi',
  SPEI: '/climate/spei',
  NDVI: '/climate/ndvi',
  ERS_FEED_GRAINS: '/ers-feed-grains/',
  ERS_LIVESTOCK_OUTLOOK: '/ers-livestock-outlook/',
  NASS_CATTLE_INVENTORY: '/nass-cattle-inventory/',
  OECD_MEAT: '/oecd/meat-consumption',
  OECD_FETCH: '/oecd/fetch',
  /** FAO 供需平衡数据 */
  FAO_SUPPLY_DEMAND: '/fao/supply-demand',
  WASDE_COMMODITIES: '/wasde/commodities',
  WASDE_METRICS: (commodity: string) => `/wasde/metrics/${commodity}`,
  WASDE_DATA: '/wasde/data',
  WASDE_STOCK_TO_USE: (commodity: string) => `/wasde/stock-to-use/${commodity}`,
  GEE_NDVI_REGIONS: '/gee-ndvi/regions',
  GEE_NDVI_SERIES: '/gee-ndvi/series',
  GEE_NDVI_SUMMARY: '/gee-ndvi/summary',
  GRACE_REGIONS: '/grace/regions',
  GRACE_SERIES: '/grace/series',
  GRACE_SUMMARY: '/grace/summary',
  GRACE_TREND: (region: string) => `/grace/trend/${region}`,
  // SECEX 月度贸易数据
  SECEX_TRADE_SUMMARY: '/secex/trade-summary',
  SECEX_TRADE_DETAIL: '/secex/trade-detail',
  // 采样端点
  SAMPLE_USA_NASS: '/usa/nass-cattle-data/sample',
  SAMPLE_EUROPE_MEAT: '/europe/meat-prod/sample',
  SAMPLE_AUSTRALIA_MLA: '/australia/mla-saleyard/sample',
  SAMPLE_URUGUAY_DRESSING: '/uruguay/weekly-dressing/sample',
  // D2: Agridata 奶制品端点
  AGRIDATA_DAIRY_PRICES: '/agridata/dairy-prices',
  AGRIDATA_RAW_MILK_PRICES: '/agridata/raw-milk-prices',
  // D4: 通用贸易端点
  TRADE_DATA: '/trade/data'
} as const

// ── 类型定义 ────────────────────────────────────────────────────────────────────

/** 统一 API 响应格式（P1-1） */
interface ApiResponse<T> {
  success: boolean
  data: T | null
  error?: string
}

/** 分页数据容器（P1-1） */
interface PaginatedData {
  rows: Record<string, unknown>[]
  total: number
  page: number
  page_size: number
}

/** 数据源信息 */
export interface SourceInfo {
  source: string
  displayName: string
  country: string
  sourceType: string
  tableCount: number
  totalRows: number
  lastFetched: string | null
  status: string
  /** 是否已废弃（DB 已删除，_TABLES 为空） */
  deprecated?: boolean
}

/** 数据表元信息 */
export interface TableMeta {
  source: string
  table: string
  rowCount: number
  columns: { name: string; type: string; dtype?: string }[]
}

/** 查询结果 */
export interface QueryResult {
  columns: { name: string; type: string }[]
  rows: any[][]
  total: number
  page: number
  pageSize: number
}

/** 后端实际返回的原始数据源结构 */
interface RawSourceItem {
  source: string
  country: string
  sourceType: string
  enabled: boolean
  lastFetched: string | null
  tableCount: number
  totalRows: number
  status: string
  tables: Array<{ table: string; rows: number; lastFetched: string | null }>
  error: string | null
}

/** 数据源列表响应（后端实际格式） */
interface SourcesResponse {
  success: boolean
  data: RawSourceItem[]
  total: number
  error?: string | null
}

/** 表列表响应 */
interface TablesResponse {
  tables: string[]
  total: number
  error?: string | null
}

/** 表结构响应 */
interface SchemaResponse {
  columns: { name: string; type: string; dtype?: string }[]
  rowCount: number
  error?: string | null
}

/** 采集响应 */
interface FetchResponse {
  success: boolean
  taskId: string
  sourceName: string
  status: string
  rowsFetched: number
  error: string | null
}

/** 批量采集响应 */
interface FetchAllResponse {
  success: boolean
  total: number
  succeeded: number
  failed: number
  tasks: Array<{
    sourceName: string
    status: string
    rowsFetched: number
    error: string | null
  }>
  error?: string | null
}

// ── API 函数 ────────────────────────────────────────────────────────────────────

/**
 * 已废弃的数据源集合。
 *
 * 后端 COLLECTOR_REGISTRY 中 _TABLES=[] 且对应 DB 文件已删除的源。
 * 前端应跳过这些源的数据采集/查询，并在 UI 中标记为"已废弃"。
 *
 * 注：
 * - owid 后端从未注册（无 collector / 无 DB），不应出现在 DEPRECATED_SOURCES。
 */
export const DEPRECATED_SOURCES: ReadonlySet<string> = new Set([
  // 当前无已废弃的数据源
])

/**
 * 判断数据源是否已废弃。
 *
 * @param source - 数据源标识
 * @returns 是否已废弃
 */
export function isDeprecatedSource(source: string): boolean {
  return DEPRECATED_SOURCES.has(source)
}

/**
 * 获取所有数据源列表
 *
 * @returns 数据源信息数组
 */
export async function getSources(): Promise<SourceInfo[]> {
  const res = await api.get<SourcesResponse>(API.SOURCES)
  const rawList = res.data ?? []

  // 后端返回的 tableCount/totalRows 可能为 0，从 tables 数组重新计算
  // displayName 后端未返回，用 source 首字母大写作为显示名
  return rawList.map((item) => {
    const tables = item.tables ?? []
    const tableCount = tables.length
    const totalRows = tables.reduce((sum, t) => sum + (t.rows ?? 0), 0)
    const lastFetched =
      tables
        .map((t) => t.lastFetched)
        .filter(Boolean)
        .sort()
        .reverse()[0] ?? item.lastFetched

    // 根据 source 名称推断 sourceType（后端未返回有效 sourceType）
    const inferredType = inferSourceType(item.source)
    // 推断 displayName
    const displayName =
      item.source.charAt(0).toUpperCase() + item.source.slice(1).replace(/_/g, ' ')
    // 标记已废弃的数据源
    const deprecated = isDeprecatedSource(item.source)

    return {
      source: item.source,
      displayName,
      country: item.country ?? '',
      sourceType: item.sourceType || inferredType,
      tableCount,
      totalRows,
      lastFetched,
      status: deprecated ? 'deprecated' : (item.status ?? 'idle'),
      deprecated
    }
  })
}

/**
 * 获取指定数据源下的所有表名
 *
 * 后端没有独立的 /sources/:source/tables 端点，表列表在 /sources/:source 的
 * tables 数组中返回。
 *
 * @param source - 数据源标识（如 "argentina", "brazil"）
 * @returns 表名数组
 */
export async function getSourceTables(source: string): Promise<string[]> {
  const res = await api.get<RawSourceItem>(API.SOURCE_TABLES(source))
  return (res.tables ?? []).map((t) => t.table)
}

/**
 * 获取指定表的 Schema 元信息
 *
 * @param source - 数据源标识
 * @param table - 表名
 * @returns 表元信息（列定义、行数）
 */
export async function getTableSchema(source: string, table: string): Promise<TableMeta> {
  const res = await api.get<SchemaResponse>(API.TABLE_SCHEMA(source, table))

  return {
    source,
    table,
    rowCount: res.rowCount ?? 0,
    columns: res.columns ?? []
  }
}

/**
 * 分页查询表数据
 *
 * 同时获取 Schema 和数据，将对象数组行转换为二维数组（与 columns 顺序对齐）。
 *
 * @param source - 数据源标识
 * @param table - 表名
 * @param page - 页码（从 1 开始），默认 1
 * @param pageSize - 每页条数，默认 50
 * @returns 查询结果（列定义 + 二维数据行 + 分页信息）
 */
export async function getTableData(
  source: string,
  table: string,
  page: number = 1,
  pageSize: number = 50,
  /**
   * 跨国源按列等值过滤（FAO/COMTRADE/MLA 等大表用）
   * 传 { column, value } 时后端会在 SQL WHERE 加 `column = ?`，
   * 避免分页拉不全（例：FAO fao_prices 75k 行，前 4 页=2k 行永远拿不到 Brazil）
   */
  filter?: { column: string; value: string },
  /**
   * 日期范围过滤（第一层约束，对应顶部"数据周期"选择器）
   * 传 [start, end] 时后端 SQL WHERE 会加 `date >= ? AND date <= ?`。
   * 适用于含 date 列的表（其他表后端会忽略）。
   */
  dateRange?: { start: string; end: string }
): Promise<QueryResult> {
  // 并行获取 Schema 和数据
  const queryParams: Record<string, string | number> = { page, page_size: pageSize }
  if (filter) {
    queryParams.filter_column = filter.column
    queryParams.filter_value = filter.value
  }
  if (dateRange) {
    queryParams.date_start = dateRange.start
    queryParams.date_end = dateRange.end
  }
  const [schemaRes, dataRes] = await Promise.all([
    api.get<SchemaResponse>(API.TABLE_SCHEMA(source, table)),
    api.get<ApiResponse<PaginatedData>>(API.TABLE_DATA(source, table), queryParams)
  ])

  // P1-1: 解包统一 API 响应格式 {success, data: PaginatedData, error?}
  const apiResp = dataRes as ApiResponse<PaginatedData>
  if (!apiResp.success || apiResp.error) {
    throw new Error(apiResp.error || '数据查询失败')
  }
  const paginated = apiResp.data ?? { rows: [], total: 0, page: 1, page_size: pageSize }

  // 使用 Schema 的列信息
  const columns: { name: string; type: string }[] = schemaRes.columns ?? []

  // 将对象行 [{col1: v1, col2: v2}, ...] 转换为二维数组 [[v1, v2], ...]
  const rows: any[][] = (paginated.rows ?? []).map((rowObj) =>
    columns.map((col) => (rowObj as Record<string, unknown>)[col.name] ?? null)
  )

  return {
    columns,
    rows,
    total: paginated.total ?? 0,
    page: paginated.page ?? page,
    pageSize: paginated.page_size ?? pageSize
  }
}

/**
 * 触发单个数据源的数据采集（异步，后台执行）
 *
 * @param source - 数据源标识
 * @returns 采集任务信息
 */
export async function fetchSource(source: string): Promise<FetchResponse> {
  return api.post<FetchResponse>(API.FETCH(source), {})
}

/**
 * 触发所有（或指定）数据源的数据采集（异步，后台执行）
 *
 * @param sourceNames - 可选，指定要采集的数据源列表；不传则采集全部
 * @returns 批量采集结果
 */
export async function fetchAllSources(sourceNames?: string[]): Promise<FetchAllResponse> {
  return api.post<FetchAllResponse>(API.FETCH_ALL, {
    sourceNames: sourceNames ?? []
  })
}

/**
 * 查询跨国数据源中属于特定国家的数据
 * 用于从 COMTRADE/FAO/MLA 等全球源中按国家标识过滤
 *
 * @param sourceDb - 数据源数据库标识（如 "comtrade", "fao"）
 * @param tableName - 表名
 * @param filter - 过滤条件 { column: 列名, value: 过滤值 }
 * @returns 过滤后的数据行数组
 */
export async function getCrossSourceData(
  sourceDb: string,
  tableName: string,
  filter: { column: string; value: string }
): Promise<any[]> {
  const res = await api.get<{ data: any[] }>(API.CROSS_SOURCE(sourceDb, tableName), {
    filter_column: filter.column,
    filter_value: filter.value
  })
  return res.data ?? []
}

// ── Phase 1: 气候额外数据 API ──

/** 气候额外数据通用响应 */
export interface ClimateExtraResponse<T = any> {
  success: boolean
  data: T
}

// ── T03: Cold Storage 冻肉库存 API ──

/** Cold Storage API 响应 */
export interface ColdStorageResponse {
  success: boolean
  data: Array<{
    year: number
    period_type: string
    period_desc: string
    commodity_desc: string
    short_desc: string
    statisticcat_desc: string
    unit_desc: string
    value: number
    state_name: string
    state_alpha: string
    reference_period_desc: string
  }>
  series: Record<string, Array<{ date: string; value: number; unit: string }>>
  commodities: string[]
  total: number
}

/**
 * 获取 USDA NASS Cold Storage 冻肉库存月度数据
 * GET /api/v1/cattle-global/cold-storage/
 */
export async function getColdStorage(
  params: { start?: string; end?: string; commodity?: string } = {}
): Promise<ColdStorageResponse> {
  return api.get<ColdStorageResponse>(
    API.COLD_STORAGE,
    buildQuery(params as Record<string, unknown>)
  )
}

/**
 * 获取 CFTC COT 持仓报告数据
 * GET /api/v1/cattle-global/climate/cftc-cot
 */
export async function getCftcCot(
  params: { commodity?: string; start?: string; end?: string } = {}
): Promise<ClimateExtraResponse> {
  return api.get<ClimateExtraResponse>(API.CFTC_COT, buildQuery(params as Record<string, unknown>))
}

/**
 * 获取 NASS 作物进度数据
 * GET /api/v1/cattle-global/climate/nass-crop
 */
export async function getNassCropProgress(
  params: { commodity?: string; stage?: string; states?: string; start?: string; end?: string } = {}
): Promise<ClimateExtraResponse> {
  return api.get<ClimateExtraResponse>(API.NASS_CROP, buildQuery(params as Record<string, unknown>))
}

/**
 * 获取 PDSI 干旱指数数据
 * GET /api/v1/cattle-global/climate/pdsi
 */
export async function getPdsi(
  params: { states?: string; start?: string; end?: string } = {}
): Promise<ClimateExtraResponse> {
  return api.get<ClimateExtraResponse>(API.PDSI, buildQuery(params as Record<string, unknown>))
}

/**
 * 获取 SPEI 标准化降水蒸散指数数据
 * GET /api/v1/cattle-global/climate/spei
 */
export async function getSpei(
  params: { regions?: string; start?: string; end?: string } = {}
): Promise<ClimateExtraResponse> {
  return api.get<ClimateExtraResponse>(API.SPEI, buildQuery(params as Record<string, unknown>))
}

/**
 * 获取 NDVI 牧区植被指数数据
 * GET /api/v1/cattle-global/climate/ndvi
 */
export async function getNdvi(
  params: { regions?: string; start?: string; end?: string } = {}
): Promise<ClimateExtraResponse> {
  return api.get<ClimateExtraResponse>(API.NDVI, buildQuery(params as Record<string, unknown>))
}

// ── CP2 T04: 4 个采样接口（架构 §4.2 + 7.1） ────────────────────────────────

/** 通用采样响应（架构 §4.2） */
export interface SampleResponse {
  data: Array<Record<string, any>>
  total: number
  sampleNote: string
  aggregated?: Record<string, any>
}

/** 把对象参数转成 query string（跳过 undefined / 空数组 / 空字符串） */
function buildQuery(params: Record<string, unknown>): Record<string, string | number> {
  const q: Record<string, string | number> = {}
  for (const [k, v] of Object.entries(params)) {
    if (v == null) continue
    if (Array.isArray(v) && v.length === 0) continue
    if (typeof v === 'string' && v === '') continue
    q[k] = v as string | number
  }
  return q
}

/**
 * 🇺🇸 美国 NASS 全美牛数据采样（42.3 万行）
 * GET /api/v1/cattle-global/usa/nass-cattle-data/sample
 */
export function sampleUsaNassCattleData(
  params: { select?: string[]; region?: string; category?: string; topN?: number } = {}
): Promise<SampleResponse> {
  const q = { ...buildQuery(params as Record<string, unknown>) }
  if (params.select?.length) q.select = params.select.join(',')
  return api.get<SampleResponse>(API.SAMPLE_USA_NASS, q)
}

/** 🇪🇺 欧盟肉类产量采样（25.7 万行） */
export function sampleEuropeMeatProd(
  params: { memberState?: string; year?: number; topN?: number } = {}
): Promise<SampleResponse> {
  return api.get<SampleResponse>(
    API.SAMPLE_EUROPE_MEAT,
    buildQuery(params as Record<string, unknown>)
  )
}

/** 🇦🇺 澳大利亚 MLA 交易市场采样（826 万行） */
export function sampleAustraliaMlaSaleyard(
  params: { saleyard?: string; indicator?: string; topN?: number } = {}
): Promise<SampleResponse> {
  return api.get<SampleResponse>(
    API.SAMPLE_AUSTRALIA_MLA,
    buildQuery(params as Record<string, unknown>)
  )
}

/** 🇺🇾 乌拉圭周度出肉率采样（3 万行） */
export function sampleUruguayWeeklyDressing(
  params: { week?: string; topN?: number } = {}
): Promise<SampleResponse> {
  return api.get<SampleResponse>(
    API.SAMPLE_URUGUAY_DRESSING,
    buildQuery(params as Record<string, unknown>)
  )
}

// ── P2: ERS Feed Grains + ERS Livestock Outlook + NASS Cattle Inventory ──

/** ERS Feed Grains API 响应 */
export interface ErsFeedGrainsResponse {
  success: boolean
  data: Array<{
    id: number
    commodity: string
    metric: string
    unit: string
    year: number
    value: number
    source_url: string
    fetched_at: string
  }>
  series: Record<string, Array<{ year: number; value: number; unit: string }>>
  commodities: string[]
  metrics: string[]
  total: number
}

/** ERS Livestock Outlook API 响应 */
export interface ErsLivestockOutlookResponse {
  success: boolean
  data: Array<{
    id: number
    category: string
    metric: string
    unit: string
    year: number
    quarter: string
    value: number
    is_forecast: boolean
    source_url: string
    fetched_at: string
  }>
  series: Record<
    string,
    Array<{
      year: number
      quarter: string
      metric: string
      value: number
      unit: string
      is_forecast: boolean
    }>
  >
  categories: string[]
  total: number
}

/** NASS Cattle Inventory API 响应 */
export interface NassCattleInventoryResponse {
  success: boolean
  data: Array<{
    id: number
    year: number
    period_type: string
    period_desc: string
    commodity_desc: string
    short_desc: string
    statisticcat_desc: string
    unit_desc: string
    value: number
    state_name: string
    state_alpha: string
    reference_period_desc: string
    inserted_at: string
  }>
  series: Record<string, Array<{ year: number; value: number; unit: string }>>
  total: number
}

/**
 * 获取 USDA ERS Feed Grains Yearbook 饲料谷物数据
 * GET /api/v1/cattle-global/ers-feed-grains/
 */
export async function getErsFeedGrains(
  params: { commodity?: string; metric?: string; start_year?: number; end_year?: number } = {}
): Promise<ErsFeedGrainsResponse> {
  return api.get<ErsFeedGrainsResponse>(
    API.ERS_FEED_GRAINS,
    buildQuery(params as Record<string, unknown>)
  )
}

/**
 * 获取 USDA ERS Livestock Outlook 牛肉展望数据
 * GET /api/v1/cattle-global/ers-livestock-outlook/
 */
export async function getErsLivestockOutlook(
  params: {
    category?: string
    year?: number
    is_forecast?: number
    start_year?: number
    end_year?: number
  } = {}
): Promise<ErsLivestockOutlookResponse> {
  return api.get<ErsLivestockOutlookResponse>(
    API.ERS_LIVESTOCK_OUTLOOK,
    buildQuery(params as Record<string, unknown>)
  )
}

/**
 * 获取 USDA NASS Cattle Inventory 牛只存栏数据
 * GET /api/v1/cattle-global/nass-cattle-inventory/
 */
export async function getNassCattleInventory(
  params: { start_year?: number; end_year?: number; statisticcat_desc?: string } = {}
): Promise<NassCattleInventoryResponse> {
  return api.get<NassCattleInventoryResponse>(
    API.NASS_CATTLE_INVENTORY,
    buildQuery(params as Record<string, unknown>)
  )
}

// ── OECD 牛肉人均消费量 API ──

import type { OecdMeatConsumptionResponse } from '@/types/cattle-global'

/**
 * 获取 OECD-FAO 牛肉人均消费量数据（含历史+预测）
 * GET /api/v1/cattle-global/oecd/meat-consumption
 */
export async function getOecdMeatConsumption(): Promise<OecdMeatConsumptionResponse> {
  return api.get<OecdMeatConsumptionResponse>(API.OECD_MEAT)
}

/**
 * 触发 OECD MEAT_CONSUMP 数据采集
 * POST /api/v1/cattle-global/oecd/fetch
 */
export async function fetchOecdData(): Promise<{
  success: boolean
  rows_inserted: number
  error?: string
}> {
  return api.post<{ success: boolean; rows_inserted: number; error?: string }>(API.OECD_FETCH, {})
}

// ── FAO 供需平衡 API ──────────────────────────────────────────────────────────

import type { FaoSupplyDemandPoint } from '@/types/cattle-global'

/** FAO 供需平衡 API 响应 */
interface FaoSupplyDemandResponse {
  success: boolean
  data: FaoSupplyDemandPoint[]
}

/**
 * 获取 FAO 各国牛肉供需平衡数据
 * GET /api/v1/cattle-global/fao/supply-demand
 *
 * @param params - 可选年份范围 { start_year?, end_year? }
 * @returns FaoSupplyDemandPoint 数组
 */
export async function getFaoSupplyDemand(
  params: { start_year?: number; end_year?: number } = {}
): Promise<FaoSupplyDemandPoint[]> {
  const queryParams: Record<string, string | number> = {}
  if (params.start_year !== undefined) queryParams.start_year = params.start_year
  if (params.end_year !== undefined) queryParams.end_year = params.end_year
  const res = await api.get<FaoSupplyDemandResponse>(
    API.FAO_SUPPLY_DEMAND,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data
}

// ── WASDE 供需报告 API ─────────────────────────────────────────────────────────

import type {
  WasdeDataPoint,
  WasdeStockToUsePoint,
  WasdeApiResponse
} from '@/types/cattle-global/wasde'

/** WASDE 品种列表响应 */
interface WasdeCommoditiesData {
  commodities: string[]
}

/** WASDE 指标列表响应 */
interface WasdeMetricsData {
  commodity: string
  metrics: string[]
}

/** WASDE 数据查询响应 */
interface WasdeDataQueryData {
  data: WasdeDataPoint[]
  commodities: string[]
  metrics: string[]
  total: number
}

/** WASDE 库存消费比响应 */
interface WasdeStockToUseData {
  data: WasdeStockToUsePoint[]
  commodity: string
  total: number
}

/**
 * 获取 WASDE 已采集的品种列表
 * GET /wasde/commodities
 */
export async function getWasdeCommodities(): Promise<string[]> {
  const res = await api.get<WasdeApiResponse<WasdeCommoditiesData>>(API.WASDE_COMMODITIES)
  return res.data?.commodities ?? []
}

/**
 * 获取指定品种的指标列表
 * GET /wasde/metrics/{commodity}
 */
export async function getWasdeMetrics(commodity: string): Promise<string[]> {
  const res = await api.get<WasdeApiResponse<WasdeMetricsData>>(API.WASDE_METRICS(commodity))
  return res.data?.metrics ?? []
}

/**
 * 查询 WASDE 供需数据
 * GET /wasde/data
 */
export async function getWasdeData(
  params: {
    commodity?: string
    metric?: string
    start_date?: string
    end_date?: string
  } = {}
): Promise<WasdeDataPoint[]> {
  const res = await api.get<WasdeApiResponse<WasdeDataQueryData>>(
    API.WASDE_DATA,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

/**
 * 获取 WASDE 库存消费比
 * GET /wasde/stock-to-use/{commodity}
 */
export async function getWasdeStockToUse(commodity: string): Promise<WasdeStockToUsePoint[]> {
  const res = await api.get<WasdeApiResponse<WasdeStockToUseData>>(
    API.WASDE_STOCK_TO_USE(commodity)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

// ── SECEX 月度贸易数据 ─────────────────────────────────────────────────────────

/** SECEX trade-summary 响应中的单行数据 */
export interface SecexTradeRow {
  period: string
  hs6: string
  flow: string
  total_usd: number
}

/** SECEX trade-summary API 响应 */
export interface SecexTradeSummaryResponse {
  data: SecexTradeRow[]
}

/**
 * 获取 SECEX 巴西月度贸易汇总数据
 * GET /api/v1/cattle-global/secex/trade-summary
 */
export async function getSecexTradeSummary(
  params: { country?: string; date_start?: string; date_end?: string } = {}
): Promise<SecexTradeRow[]> {
  const res = await api.get<ApiResponse<SecexTradeSummaryResponse>>(
    API.SECEX_TRADE_SUMMARY,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

// ── SECEX 贸易明细 API ──────────────────────────────────────────────────────────

/** SECEX trade-detail 查询参数 */
export interface SecexTradeDetailParams {
  /** NCM 编码（HS8 级别），可选 */
  ncm?: string
  /** 巴西州名缩写，可选 */
  state?: string
  /** 贸易流向：export | import，可选 */
  flow?: string
  /** 起始日期 YYYY-MM-DD，可选 */
  start_date?: string
  /** 截止日期 YYYY-MM-DD，可选 */
  end_date?: string
  /** 页码，默认 1 */
  page?: number
  /** 每页条数，默认 20 */
  page_size?: number
}

/** SECEX trade-detail 响应中的单行数据 */
export interface SecexTradeDetailRow {
  period: string
  hs6: string
  ncm: string
  flow_es: string
  flow_zh: string
  state_es: string
  transport_es: string
  customs_office_es: string
  value_usd: number
  weight_kg: number
  qty_stat: number
  freight_usd: number
  insurance_usd: number
}

/** SECEX trade-detail API 分页响应 */
export interface SecexTradeDetailResponse {
  rows: SecexTradeDetailRow[]
  total: number
  page: number
  page_size: number
}

/**
 * 获取 SECEX 巴西贸易明细数据（分页、可筛选）
 * GET /api/v1/cattle-global/secex/trade-detail
 */
export async function getSecexTradeDetail(
  params: SecexTradeDetailParams = {}
): Promise<SecexTradeDetailResponse> {
  const res = await api.get<ApiResponse<SecexTradeDetailResponse>>(
    API.SECEX_TRADE_DETAIL,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) {
    return { rows: [], total: 0, page: params.page ?? 1, page_size: params.page_size ?? 20 }
  }
  return res.data
}

// ── US Drought Monitor ───────────────────────────────────────────────────────────

/** 干旱监测数据行（与后端 /us-drought/monitor 返回格式匹配） */
export interface DroughtMonitorRow {
  date: string
  d0: number
  d1: number
  d2: number
  d3: number
  d4: number
  none: number
  population_affected?: number
  area_sqmi?: number
  total_area_pct?: number
}

/** US Drought Monitor API 路径 */
const DROUGHT = {
  MONITOR: '/us-drought/monitor'
} as const

/**
 * 获取 US Drought Monitor 干旱监测数据（按日期透视）
 * GET /api/v1/cattle-global/us-drought/monitor
 *
 * @param params - 可选日期范围 { start_date?, end_date? }
 * @returns DroughtMonitorRow 数组
 */
export async function getDroughtMonitor(
  params: { start_date?: string; end_date?: string } = {}
): Promise<DroughtMonitorRow[]> {
  const res = await api.get<ApiResponse<DroughtMonitorRow[]>>(
    DROUGHT.MONITOR,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data
}

// ── AMS LMR 活牛与盒装牛肉价格 API ──────────────────────────────────────────

/** AMS LMR 活牛价格数据行 */
export interface AmsLmrCattlePriceRow {
  date: string
  quality_grade: string
  weight_range: string
  trade_type: string
  price_type: string
  avg_price_cwt: number
  avg_dress_pct: number
  head_count: number
  region: string
}

/** AMS LMR 盒装牛肉价格数据行 */
export interface AmsLmrBoxedBeefRow {
  date: string
  quality_grade: string
  cut_type: string
  load_count: number
  avg_price_cwt: number
  change_prev_week: number
  change_prev_year: number
  region: string
}

/** AMS LMR API 路径 */
const AMS_LMR = {
  CATTLE_PRICES: '/ams-lmr/cattle-prices',
  BOXED_BEEF: '/ams-lmr/boxed-beef'
} as const

/**
 * 获取 AMS LMR 活牛价格数据
 * GET /api/v1/cattle-global/ams-lmr/cattle-prices
 *
 * @param params - 可选日期范围 { start_date?, end_date? }
 * @returns 活牛价格数据数组
 */
export async function getAmsLmrCattlePrices(
  params: { start_date?: string; end_date?: string } = {}
): Promise<AmsLmrCattlePriceRow[]> {
  const res = await api.get<ApiResponse<AmsLmrCattlePriceRow[]>>(
    AMS_LMR.CATTLE_PRICES,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data
}

/**
 * 获取 AMS LMR 盒装牛肉价格数据
 * GET /api/v1/cattle-global/ams-lmr/boxed-beef
 *
 * @param params - 可选日期范围 { start_date?, end_date? }
 * @returns 盒装牛肉价格数据数组
 */
export async function getAmsLmrBoxedBeef(
  params: { start_date?: string; end_date?: string } = {}
): Promise<AmsLmrBoxedBeefRow[]> {
  const res = await api.get<ApiResponse<AmsLmrBoxedBeefRow[]>>(
    AMS_LMR.BOXED_BEEF,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data
}

// ── 辅助函数 ────────────────────────────────────────────────────────────────────

/**
 * 根据 source 名称推断数据源类型。
 * 后端 sourceType 字段暂未填充，前端根据已知分类推断。
 *
 * 所有分类集合引用自 @/types/cattle-global 中的单一真相来源常量。
 */
function inferSourceType(source: string): string {
  // 已废弃的数据源
  if (isDeprecatedSource(source)) return 'deprecated'

  // 使用从 common.ts 导入的分类常量
  const climateSources = new Set<string>(CLIMATE_SOURCES)
  const orgSources = new Set<string>(ORG_SOURCES)
  const countrySources = new Set<string>([...COUNTRY_IDS, ...EXTENDED_COUNTRY_SOURCES])

  if (climateSources.has(source)) return 'climate'
  if (orgSources.has(source)) return 'scraper'
  if (countrySources.has(source)) return 'api'
  return 'batch'
}

// ── GEE NDVI ─────────────────────────────────────────────────────────────────────

/**
 * 获取 NDVI 牧区列表
 * GET /gee-ndvi/regions
 */
export async function getNdviRegions(): Promise<string[]> {
  const res = await api.get<{ success: boolean; data: { regions: string[] } }>(API.GEE_NDVI_REGIONS)
  if (!res.success || !res.data) return []
  return res.data.regions ?? []
}

/**
 * 查询 NDVI 时序数据
 * GET /gee-ndvi/series
 */
export async function getNdviSeries(
  params: {
    region?: string
    start_date?: string
    end_date?: string
  } = {}
): Promise<Record<string, unknown>[]> {
  const res = await api.get<{ success: boolean; data: { data: Record<string, unknown>[] } }>(
    API.GEE_NDVI_SERIES,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

/**
 * 获取 NDVI 汇总统计
 * GET /gee-ndvi/summary
 */
export async function getNdviSummary(): Promise<Record<string, unknown>[]> {
  const res = await api.get<{ success: boolean; data: { data: Record<string, unknown>[] } }>(
    API.GEE_NDVI_SUMMARY
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

// ── GRACE ─────────────────────────────────────────────────────────────────────────

/**
 * 获取 GRACE 牧区列表
 * GET /grace/regions
 */
export async function getGraceRegions(): Promise<string[]> {
  const res = await api.get<{ success: boolean; data: { regions: string[] } }>(API.GRACE_REGIONS)
  if (!res.success || !res.data) return []
  return res.data.regions ?? []
}

/**
 * 查询 TWS 异常时序数据
 * GET /grace/series
 */
export async function getGraceSeries(
  params: {
    region?: string
    start_date?: string
    end_date?: string
  } = {}
): Promise<Record<string, unknown>[]> {
  const res = await api.get<{ success: boolean; data: { data: Record<string, unknown>[] } }>(
    API.GRACE_SERIES,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

/**
 * 获取 TWS 汇总统计
 * GET /grace/summary
 */
export async function getGraceSummary(): Promise<Record<string, unknown>[]> {
  const res = await api.get<{ success: boolean; data: { data: Record<string, unknown>[] } }>(
    API.GRACE_SUMMARY
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

/**
 * 获取 TWS 趋势
 * GET /grace/trend/{region}
 */
export async function getGraceTrend(region: string, months = 60): Promise<Record<string, unknown>> {
  const res = await api.get<{ success: boolean; data: Record<string, unknown> }>(
    `${API.GRACE_TREND(region)}?months=${months}`
  )
  if (!res.success || !res.data) return {}
  return res.data
}

// ── D2: Agridata 奶制品 API ────────────────────────────────────────────────────

/** 奶制品价格 API 响应 */
interface DairyPricesResponse {
  data: Record<string, unknown>[]
  total: number
}

/**
 * 获取 Agridata 奶制品价格数据
 * GET /api/v1/cattle-global/agridata/dairy-prices
 */
export async function getDairyPrices(
  params: {
    member_state_code?: string
    product_name?: string
    start?: string
    end?: string
    limit?: number
    offset?: number
  } = {}
): Promise<{ data: Record<string, unknown>[]; total: number }> {
  const res = await api.get<ApiResponse<DairyPricesResponse>>(
    API.AGRIDATA_DAIRY_PRICES,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return { data: [], total: 0 }
  return res.data
}

/**
 * 获取 Agridata 原料奶价格数据
 * GET /api/v1/cattle-global/agridata/raw-milk-prices
 */
export async function getRawMilkPrices(
  params: {
    member_state_code?: string
    product_name?: string
    start?: string
    end?: string
    limit?: number
    offset?: number
  } = {}
): Promise<{ data: Record<string, unknown>[]; total: number }> {
  const res = await api.get<ApiResponse<DairyPricesResponse>>(
    API.AGRIDATA_RAW_MILK_PRICES,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return { data: [], total: 0 }
  return res.data
}

// ── D4: 通用贸易 API ───────────────────────────────────────────────────────────

/** 贸易数据 API 响应 */
interface TradeDataResponse {
  data: Record<string, unknown>[]
  total: number
}

/**
 * 获取 6 国贸易数据
 * GET /api/v1/cattle-global/trade/data?table={table_name}
 *
 * @param table - 表名: india_exports | japan_imports | korea_imports | mexico_exports | paraguay_exports | south_africa_exports
 * @param params - 可选日期范围和分页
 */
export async function getCountryTrade(
  table: string,
  params: { start?: string; end?: string; limit?: number; offset?: number } = {}
): Promise<{ data: Record<string, unknown>[]; total: number }> {
  const queryParams: Record<string, string | number> = { table }
  if (params.start) queryParams.start = params.start
  if (params.end) queryParams.end = params.end
  if (params.limit) queryParams.limit = params.limit
  if (params.offset) queryParams.offset = params.offset

  const res = await api.get<ApiResponse<TradeDataResponse>>(API.TRADE_DATA, queryParams)
  if (!res.success || !res.data) return { data: [], total: 0 }
  return res.data
}
