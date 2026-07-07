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

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

// ── 类型定义 ────────────────────────────────────────────────────────────────────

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

/** 数据查询响应（后端 DDD CGDDDQueryResult 映射） */
interface DataResponse {
  rows: Record<string, unknown>[]
  columns?: { name: string; type: string }[]
  total: number
  page: number
  pageSize: number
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
 */
export const DEPRECATED_SOURCES: ReadonlySet<string> = new Set([
  'oecd',  // cattle_oecd.db 已删除
  'owid',  // cattle_owid.db 已删除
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
  const res = await api.get<SourcesResponse>('/sources')
  const rawList = res.data ?? []

  // 后端返回的 tableCount/totalRows 可能为 0，从 tables 数组重新计算
  // displayName 后端未返回，用 source 首字母大写作为显示名
  return rawList.map((item) => {
    const tables = item.tables ?? []
    const tableCount = tables.length
    const totalRows = tables.reduce((sum, t) => sum + (t.rows ?? 0), 0)
    const lastFetched = tables
      .map((t) => t.lastFetched)
      .filter(Boolean)
      .sort()
      .reverse()[0] ?? item.lastFetched

    // 根据 source 名称推断 sourceType（后端未返回有效 sourceType）
    const inferredType = inferSourceType(item.source)
    // 推断 displayName
    const displayName = item.source.charAt(0).toUpperCase() + item.source.slice(1).replace(/_/g, ' ')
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
      deprecated,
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
  const res = await api.get<RawSourceItem>(
    `/sources/${encodeURIComponent(source)}`
  )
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
  const res = await api.get<SchemaResponse>(
    `/schema/${encodeURIComponent(source)}/${encodeURIComponent(table)}`
  )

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
  pageSize: number = 50
): Promise<QueryResult> {
  // 并行获取 Schema 和数据
  const [schemaRes, dataRes] = await Promise.all([
    api.get<SchemaResponse>(
      `/schema/${encodeURIComponent(source)}/${encodeURIComponent(table)}`
    ),
    api.get<DataResponse>(
      `/data/${encodeURIComponent(source)}/${encodeURIComponent(table)}`,
      { page, page_size: pageSize }
    )
  ])

  // 使用 Schema 的列信息（或数据响应中自带的 columns）
  const columns: { name: string; type: string }[] =
    dataRes.columns ?? schemaRes.columns ?? []

  // 将对象行 [{col1: v1, col2: v2}, ...] 转换为二维数组 [[v1, v2], ...]
  const rows: any[][] = (dataRes.rows ?? []).map((rowObj) =>
    columns.map((col) => (rowObj as Record<string, unknown>)[col.name] ?? null)
  )

  return {
    columns,
    rows,
    total: dataRes.total ?? 0,
    page: dataRes.page ?? page,
    pageSize: dataRes.pageSize ?? pageSize
  }
}

/**
 * 触发单个数据源的数据采集（异步，后台执行）
 *
 * @param source - 数据源标识
 * @returns 采集任务信息
 */
export async function fetchSource(source: string): Promise<FetchResponse> {
  return api.post<FetchResponse>(
    `/fetch/${encodeURIComponent(source)}`,
    {}
  )
}

/**
 * 触发所有（或指定）数据源的数据采集（异步，后台执行）
 *
 * @param sourceNames - 可选，指定要采集的数据源列表；不传则采集全部
 * @returns 批量采集结果
 */
export async function fetchAllSources(sourceNames?: string[]): Promise<FetchAllResponse> {
  return api.post<FetchAllResponse>('/fetch-all', {
    sourceNames: sourceNames ?? []
  })
}

/**
 * 查询跨国数据源中属于特定国家的数据
 * 用于从 OWID/COMTRADE/FAO/MLA 等全球源中按国家标识过滤
 *
 * @param sourceDb - 数据源数据库标识（如 "owid", "comtrade", "fao"）
 * @param tableName - 表名
 * @param filter - 过滤条件 { column: 列名, value: 过滤值 }
 * @returns 过滤后的数据行数组
 */
export async function getCrossSourceData(
  sourceDb: string,
  tableName: string,
  filter: { column: string; value: string }
): Promise<any[]> {
  const res = await api.get<{ data: any[] }>(
    `/cross-source/${encodeURIComponent(sourceDb)}/${encodeURIComponent(tableName)}`,
    { filter_column: filter.column, filter_value: filter.value }
  )
  return res.data ?? []
}

// ── 辅助函数 ────────────────────────────────────────────────────────────────────

/**
 * 根据 source 名称推断数据源类型。
 * 后端 sourceType 字段暂未填充，前端根据已知分类推断。
 */
function inferSourceType(source: string): string {
  // 已废弃的数据源
  if (isDeprecatedSource(source)) return 'deprecated'

  const climateSources = new Set(['climate'])
  const orgSources = new Set(['comtrade', 'fao', 'mla', 'oecd', 'owid'])
  const countrySources = new Set([
    'argentina', 'brazil', 'usa', 'australia', 'canada',
    'europe', 'new_zealand', 'uruguay', 'bolivia', 'chile',
    'paraguay', 'india', 'china', 'japan', 'south_korea'
  ])

  if (climateSources.has(source)) return 'climate'
  if (orgSources.has(source)) return 'scraper'
  if (countrySources.has(source)) return 'api'
  return 'batch'
}
