/**
 * 行业数据 API 层
 * =================
 * 封装对 /api/v1/cattle-global/data/{source}/{table} 的数据查询接口。
 *
 * 使用项目现有的 createRawApi 模式，通过 authFetch 自动携带 JWT。
 *
 * 端点：
 *   GET /data/:source/:table?page=&page_size= → getTableData()
 *   GET /sources                                 → getSources()
 */

import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

// ── 类型定义 ────────────────────────────────────────────────────────────────────

/** 数据查询列定义 */
export interface IndustryColumn {
  name: string
  type: string
}

/** 数据查询响应 */
export interface IndustryDataResponse {
  rows: Record<string, unknown>[]
  columns?: IndustryColumn[]
  total: number
  page: number
  pageSize: number
}

/** 查询参数 */
export interface IndustryDataParams {
  page?: number
  page_size?: number
}

/** 数据源信息 */
export interface IndustrySourceInfo {
  source: string
  displayName: string
  country: string
  sourceType: string
  tableCount: number
  totalRows: number
  lastFetched: string | null
  status: string
}

/** 数据源列表响应 */
interface SourcesResponse extends ApiResponse<
  Array<{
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
  }>
> {
  success: boolean
  total: number
  error?: string | null
}

// ── API 函数 ────────────────────────────────────────────────────────────────────

/**
 * 分页查询指定数据源下的表数据
 *
 * @param source - 数据源标识（如 "china_imports", "cme_futures"）
 * @param table - 表名（如 "monthly_imports"）
 * @param params - 可选查询参数（page, page_size）
 * @returns 查询结果（对象数组 + 分页信息）
 */
export async function getTableData(
  source: string,
  table: string,
  params?: IndustryDataParams
): Promise<IndustryDataResponse> {
  const queryParams: Record<string, unknown> = {}
  if (params?.page !== undefined) queryParams.page = params.page
  if (params?.page_size !== undefined) queryParams.page_size = params.page_size

  const res = await api.get<IndustryDataResponse>(
    `/data/${encodeURIComponent(source)}/${encodeURIComponent(table)}`,
    queryParams
  )

  return {
    rows: res.rows ?? [],
    columns: res.columns ?? [],
    total: res.total ?? 0,
    page: res.page ?? 1,
    pageSize: res.pageSize ?? 500
  }
}

/**
 * 获取所有数据源列表
 *
 * @returns 数据源信息数组
 */
export async function getSources(): Promise<IndustrySourceInfo[]> {
  const res = await api.get<SourcesResponse>('/sources')
  const rawList = res.data ?? []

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

    const displayName =
      item.source.charAt(0).toUpperCase() + item.source.slice(1).replace(/_/g, ' ')

    return {
      source: item.source,
      displayName,
      country: item.country ?? '',
      sourceType: item.sourceType ?? 'api',
      tableCount,
      totalRows,
      lastFetched,
      status: item.status ?? 'idle'
    }
  })
}
