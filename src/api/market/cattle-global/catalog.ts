/**
 * Cattle Global 数据源目录与表数据查询。
 *
 * 覆盖 `/sources`、`/schema/{source}/{table}`、`/data/{source}/{table}`
 * 三条路由：数据源/表元信息类型、分页表数据查询，以及按 source 名推断
 * 数据源类型的辅助函数。
 */

import {
  COUNTRY_IDS,
  CLIMATE_SOURCES,
  ORG_SOURCES,
  EXTENDED_COUNTRY_SOURCES
} from '@/types/cattle-global'
import { api, API, isDeprecatedSource } from './core'
import type { LegacyApiResponse, PaginatedData } from './core'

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
  rows: (string | number | null)[][]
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
interface _SourcesResponse {
  success: boolean
  data: RawSourceItem[]
  total: number
  error?: string | null
}

/** 表列表响应 */
interface _TablesResponse {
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
interface _FetchResponse {
  success: boolean
  taskId: string
  sourceName: string
  status: string
  rowsFetched: number
  error: string | null
}

/** 批量采集响应 */
interface _FetchAllResponse {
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
    api.get<LegacyApiResponse<PaginatedData>>(API.TABLE_DATA(source, table), queryParams)
  ])

  // P1-1: 解包统一 API 响应格式 {success, data: PaginatedData, error?}
  const apiResp = dataRes as LegacyApiResponse<PaginatedData>
  if (!apiResp.success || apiResp.error) {
    throw new Error(apiResp.error || '数据查询失败')
  }
  const paginated = apiResp.data ?? { rows: [], total: 0, page: 1, page_size: pageSize }

  // 使用 Schema 的列信息
  const columns: { name: string; type: string }[] = schemaRes.columns ?? []

  // 将对象行 [{col1: v1, col2: v2}, ...] 转换为二维数组 [[v1, v2], ...]
  const rows: (string | number | null)[][] = (paginated.rows ?? []).map((rowObj) =>
    columns.map(
      (col) => ((rowObj as Record<string, unknown>)[col.name] as string | number | null) ?? null
    )
  )

  return {
    columns,
    rows,
    total: paginated.total ?? 0,
    page: paginated.page ?? page,
    pageSize: paginated.page_size ?? pageSize
  }
}
// ── 辅助函数 ────────────────────────────────────────────────────────────────────

/**
 * 根据 source 名称推断数据源类型。
 * 后端 sourceType 字段暂未填充，前端根据已知分类推断。
 *
 * 所有分类集合引用自 @/types/cattle-global 中的单一真相来源常量。
 */
function _inferSourceType(source: string): string {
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
