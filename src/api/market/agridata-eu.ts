/**
 * Agridata EU 数据查询 API 层
 * ===========================
 * 封装 Cattle Global DDD API 中 Agridata 相关表的数据查询接口。
 *
 * 使用项目现有的 createRawApi 模式（与 cattle-global.ts 一致），
 * 通过 authFetch 自动携带 JWT、401 重试、refreshSession 兜底。
 *
 * 端点映射（复用通用 DDD 端点 /data/{source}/{table}）：
 *   GET  /data/agridata/agridata_beef_prices     → getAgridataBeefPrices()
 *   GET  /data/agridata/agridata_cereals_prices   → getAgridataCerealPrices()
 */

import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse as SharedApiResponse } from '@/types/api'
import type {
  AgridataBeefPrice,
  AgridataCerealPrice,
  AgridataDairyPrice,
  AgridataRawMilkPrice
} from '@/types/agridata-eu'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

// ── API 路径常量 ──

/** Agridata 数据源标识（对应后端 DB_PATHS["agridata"] = cattle_europe.db） */
const AGRIDATA_SOURCE = 'agridata'

const API = {
  /** 牛肉价格表 */
  BEEF_PRICES: `/data/${AGRIDATA_SOURCE}/agridata_beef_prices`,
  /** 谷物价格表（注意：后端表名是单数 cereal，非复数 cereals） */
  CEREALS_PRICES: `/data/${AGRIDATA_SOURCE}/agridata_cereal_prices`,
  /** D2: 奶制品价格 */
  DAIRY_PRICES: '/agridata/dairy-prices',
  /** D2: 原料奶价格 */
  RAW_MILK_PRICES: '/agridata/raw-milk-prices'
} as const

// ── 内部类型 ──

/** 后端分页数据容器 */
interface PaginatedData<T> {
  rows: T[]
  total: number
  page: number
  page_size: number
}

/** 后端统一 API 响应格式 */
interface LegacyApiResponse<T> {
  success: boolean
  data: T | null
  error?: string
}

// ── 查询参数类型 ──

/** 牛肉价格查询参数 */
export interface AgridataBeefQuery {
  /** 成员国代码列表，如 ["DE", "FR"]，不传返回全部 */
  member_state_codes?: string[]
  /** 产品类别：'liveAnimals' 活牛 / 'carcasses' 胴体 */
  categories?: ('liveAnimals' | 'carcasses')[]
  /** 起始日期 (YYYY-MM-DD) */
  begin_date?: string
  /** 结束日期 (YYYY-MM-DD) */
  end_date?: string
  /** 页码，默认 1 */
  page?: number
  /** 每页条数，默认 500 */
  page_size?: number
}

/** 谷物价格查询参数 */
export interface AgridataCerealQuery {
  /** 成员国代码列表 */
  member_state_codes?: string[]
  /** 产品名称列表，如 ["Feed wheat", "Maize"] */
  product_names?: string[]
  /** 起始日期 (YYYY-MM-DD) */
  begin_date?: string
  /** 结束日期 (YYYY-MM-DD) */
  end_date?: string
  /** 页码，默认 1 */
  page?: number
  /** 每页条数，默认 500 */
  page_size?: number
}

// ── 辅助函数 ──

/**
 * 将查询参数转换为 query string 对象。
 * 跳过 undefined / 空数组 / 空字符串。
 */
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

// ── API 函数 ──

/**
 * 获取 Agridata 牛肉价格数据（分页）。
 *
 * GET /api/v1/cattle-global/data/agridata/agridata_beef_prices
 *
 * @param params - 可选查询参数（成员国、类别、日期范围、分页）
 * @returns 牛肉价格数组
 */
export async function getAgridataBeefPrices(
  params: AgridataBeefQuery = {}
): Promise<AgridataBeefPrice[]> {
  const queryParams: Record<string, unknown> = {
    page: params.page ?? 1,
    page_size: params.page_size ?? 500
  }
  if (params.member_state_codes?.length) {
    queryParams.member_state_codes = params.member_state_codes.join(',')
  }
  if (params.categories?.length) {
    queryParams.categories = params.categories.join(',')
  }
  if (params.begin_date) queryParams.begin_date = params.begin_date
  if (params.end_date) queryParams.end_date = params.end_date

  const res = await api.get<LegacyApiResponse<PaginatedData<AgridataBeefPrice>>>(
    API.BEEF_PRICES,
    buildQuery(queryParams)
  )

  if (!res.success || res.error) {
    console.warn('[Agridata API] 牛肉价格查询失败:', res.error)
    return []
  }
  return res.data?.rows ?? []
}

/**
 * 获取 Agridata 谷物价格数据（分页）。
 *
 * GET /api/v1/cattle-global/data/agridata/agridata_cereals_prices
 *
 * @param params - 可选查询参数（成员国、产品名、日期范围、分页）
 * @returns 谷物价格数组
 */
export async function getAgridataCerealPrices(
  params: AgridataCerealQuery = {}
): Promise<AgridataCerealPrice[]> {
  const queryParams: Record<string, unknown> = {
    page: params.page ?? 1,
    page_size: params.page_size ?? 500
  }
  if (params.member_state_codes?.length) {
    queryParams.member_state_codes = params.member_state_codes.join(',')
  }
  if (params.product_names?.length) {
    queryParams.product_names = params.product_names.join(',')
  }
  if (params.begin_date) queryParams.begin_date = params.begin_date
  if (params.end_date) queryParams.end_date = params.end_date

  const res = await api.get<LegacyApiResponse<PaginatedData<AgridataCerealPrice>>>(
    API.CEREALS_PRICES,
    buildQuery(queryParams)
  )

  if (!res.success || res.error) {
    console.warn('[Agridata API] 谷物价格查询失败:', res.error)
    return []
  }
  return res.data?.rows ?? []
}

/**
 * 一次性获取 Agridata 牛肉价格全部数据（多页合并）。
 *
 * 内部循环分页拉取，直到拿完所有数据或达到最大页数限制。
 * 适用于前端 extractors 需要全量数据做分组聚合的场景。
 *
 * @param params - 查询参数（不含 page/page_size）
 * @param maxPages - 最大分页数，默认 8（8 × 500 = 4000 行）
 * @returns 牛肉价格全量数组
 */
export async function getAgridataBeefPricesAll(
  params: Omit<AgridataBeefQuery, 'page' | 'page_size'> = {},
  maxPages: number = 8
): Promise<AgridataBeefPrice[]> {
  const allRows: AgridataBeefPrice[] = []
  const pageSize = 500

  for (let page = 1; page <= maxPages; page++) {
    const rows = await getAgridataBeefPrices({
      ...params,
      page,
      page_size: pageSize
    })
    if (rows.length === 0) break
    allRows.push(...rows)
    if (rows.length < pageSize) break
  }

  return allRows
}

/**
 * 一次性获取 Agridata 谷物价格全部数据（多页合并）。
 *
 * @param params - 查询参数（不含 page/page_size）
 * @param maxPages - 最大分页数，默认 8
 * @returns 谷物价格全量数组
 */
export async function getAgridataCerealPricesAll(
  params: Omit<AgridataCerealQuery, 'page' | 'page_size'> = {},
  maxPages: number = 8
): Promise<AgridataCerealPrice[]> {
  const allRows: AgridataCerealPrice[] = []
  const pageSize = 500

  for (let page = 1; page <= maxPages; page++) {
    const rows = await getAgridataCerealPrices({
      ...params,
      page,
      page_size: pageSize
    })
    if (rows.length === 0) break
    allRows.push(...rows)
    if (rows.length < pageSize) break
  }

  return allRows
}

// ── D2: 奶制品 API 函数 ──

/** 奶制品价格后端响应 */
interface DairyApiResponse {
  data: Record<string, unknown>[]
  total: number
}

/**
 * 获取 Agridata 奶制品价格全量数据。
 * GET /api/v1/cattle-global/agridata/dairy-prices
 */
export async function getDairyPricesAll(maxPages: number = 4): Promise<AgridataDairyPrice[]> {
  const allRows: AgridataDairyPrice[] = []
  const pageSize = 5000

  for (let page = 0; page < maxPages; page++) {
    const res = await api.get<LegacyApiResponse<DairyApiResponse>>(API.DAIRY_PRICES, {
      limit: pageSize,
      offset: page * pageSize
    })
    if (!res.success || !res.data) break
    const rows = res.data.data ?? []
    if (rows.length === 0) break
    allRows.push(...(rows as unknown as AgridataDairyPrice[]))
    if (rows.length < pageSize) break
  }

  return allRows
}

/**
 * 获取 Agridata 原料奶价格全量数据。
 * GET /api/v1/cattle-global/agridata/raw-milk-prices
 */
export async function getRawMilkPricesAll(maxPages: number = 4): Promise<AgridataRawMilkPrice[]> {
  const allRows: AgridataRawMilkPrice[] = []
  const pageSize = 5000

  for (let page = 0; page < maxPages; page++) {
    const res = await api.get<LegacyApiResponse<DairyApiResponse>>(API.RAW_MILK_PRICES, {
      limit: pageSize,
      offset: page * pageSize
    })
    if (!res.success || !res.data) break
    const rows = res.data.data ?? []
    if (rows.length === 0) break
    allRows.push(...(rows as unknown as AgridataRawMilkPrice[]))
    if (rows.length < pageSize) break
  }

  return allRows
}
