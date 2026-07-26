// 市场数据 API（端口 8002）
// 路径格式：${SQLITE_API_URL}/market-data/xxx → /api/v1/market-data/xxx（匹配后端路由）
const SQLITE_API_URL = import.meta.env.VITE_MARKET_DATA_API_URL || '/api/v1'

import { logger } from '@/utils/logger'
import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { createRawApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'
import dayjs from 'dayjs'

const _raw = createRawApi(`${SQLITE_API_URL}/market-data`)

export interface ProductData {
  id?: number
  厂号: string
  产品名称: string
  产品分类: string
  供货类型: string
  产地: string
  价格: string
  价格单位: string
  价格_元_吨?: number
  数量: string
  数量单位: string
  数量_吨?: number
  仓库: string
  更新时间?: string
  链接?: string
  爬取时间?: string
}

export interface ProductQueryParams {
  page?: number
  pageSize?: number
  keyword?: string
  productName?: string
  factoryNumber?: string
  category?: string
  supplyType?: string
  location?: string
  warehouse?: string
  priceMin?: number
  priceMax?: number
  quantityMin?: number
  quantityMax?: number
  startDate?: string
  endDate?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export interface ProductListResponse extends ApiResponse<ProductData[]> {
  total: number
  page: number
  pageSize: number
}

/**
 * 获取产品列表（支持分页和筛选）
 * 兼容模式：如果后端不支持分页参数，会返回所有数据
 */
export async function getProducts(params?: ProductQueryParams) {
  try {
    const queryParams: Record<string, string> = {}
    if (params) {
      if (params.page) queryParams.page = String(params.page)
      if (params.pageSize) queryParams.pageSize = String(params.pageSize)
      if (params.keyword) queryParams.keyword = params.keyword
      if (params.productName) queryParams.productName = params.productName
      if (params.factoryNumber) queryParams.factoryNumber = params.factoryNumber
      if (params.category) queryParams.category = params.category
      if (params.supplyType) queryParams.supplyType = params.supplyType
      if (params.location) queryParams.location = params.location
      if (params.warehouse) queryParams.warehouse = params.warehouse
      if (params.priceMin !== undefined) queryParams.priceMin = String(params.priceMin)
      if (params.priceMax !== undefined) queryParams.priceMax = String(params.priceMax)
      if (params.quantityMin !== undefined) queryParams.quantityMin = String(params.quantityMin)
      if (params.quantityMax !== undefined) queryParams.quantityMax = String(params.quantityMax)
      if (params.startDate) queryParams.startDate = params.startDate
      if (params.endDate) queryParams.endDate = params.endDate
      if (params.sortBy) queryParams.sortBy = params.sortBy
      if (params.sortOrder) queryParams.sortOrder = params.sortOrder
    }

    const result: Record<string, unknown> = await _raw.get('/products', queryParams)

    let data: unknown[] = []
    let total = 0
    let page = params?.page || 1
    let pageSize = params?.pageSize || 20

    if (result.data && Array.isArray(result.data)) {
      data = result.data as unknown[]
      total = (result.total as number) ?? data.length
      page = (result.page as number) || page
      pageSize = (result.pageSize as number) || pageSize
    } else if (Array.isArray(result)) {
      data = result as unknown[]
      total = data.length
    }

    return { data, total, page, pageSize, error: null }
  } catch (error: unknown) {
    logger.error('❌ 获取产品列表失败:', error)
    return { data: [], total: 0, page: 1, pageSize: 20, error: getErrorMessage(error) }
  }
}

/**
 * 获取产品总数
 */
export async function getProductsCount(
  params?: Omit<ProductQueryParams, 'page' | 'pageSize' | 'sortBy' | 'sortOrder'>
) {
  try {
    const queryParams: Record<string, string> = { page: '1', pageSize: '1' }
    if (params) {
      if (params.keyword) queryParams.keyword = params.keyword
      if (params.productName) queryParams.productName = params.productName
      if (params.factoryNumber) queryParams.factoryNumber = params.factoryNumber
      if (params.category) queryParams.category = params.category
      if (params.supplyType) queryParams.supplyType = params.supplyType
      if (params.location) queryParams.location = params.location
      if (params.warehouse) queryParams.warehouse = params.warehouse
      if (params.priceMin !== undefined) queryParams.priceMin = String(params.priceMin)
      if (params.priceMax !== undefined) queryParams.priceMax = String(params.priceMax)
      if (params.quantityMin !== undefined) queryParams.quantityMin = String(params.quantityMin)
      if (params.quantityMax !== undefined) queryParams.quantityMax = String(params.quantityMax)
      if (params.startDate) queryParams.startDate = params.startDate
      if (params.endDate) queryParams.endDate = params.endDate
    }

    const result: Record<string, unknown> = await _raw.get('/products', queryParams)

    if (typeof result?.total === 'number') return { data: result.total, error: null }
    if (Array.isArray(result?.data)) return { data: (result.data as unknown[]).length, error: null }
    if (Array.isArray(result)) return { data: (result as unknown[]).length, error: null }
    return { data: 0, error: null }
  } catch (error: unknown) {
    logger.error('获取产品总数失败:', error)
    return { data: 0, error: getErrorMessage(error) }
  }
}

/**
 * 根据 ID 获取产品
 */
export async function getProductById(id: number) {
  try {
    const result = await _raw.get(`/products/${id}`)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 创建产品
 */
export async function createProduct(data: Partial<ProductData>) {
  try {
    const result = await _raw.post('/products', data)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('创建产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 更新产品
 */
export async function updateProduct(id: number, data: Partial<ProductData>) {
  try {
    const result = await _raw.put(`/products/${id}`, data)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('更新产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 删除产品
 */
export async function deleteProduct(id: number) {
  try {
    const result = await _raw.del(`/products/${id}`)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('删除产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 批量删除产品
 */
export async function batchDeleteProducts(ids: number[]) {
  try {
    const result = await _raw.post('/products/batch-delete', { ids })
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('批量删除产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 获取指定字段的去重值（用于筛选项）
 * ⚠️ 此函数已废弃，v2 不再提供 /distinct/{field} 端点，请使用 getAllDistinctValues() 替代
 */
export async function getDistinctValues(field: string) {
  try {
    const result: Record<string, unknown> = await _raw.get(`/distinct/${field}`)
    return { data: (result.values as unknown[]) || [], error: null }
  } catch (error: unknown) {
    logger.error(`获取${field}去重值失败:`, error)
    return { data: [], error: getErrorMessage(error) }
  }
}

/**
 * 批量获取所有筛选字段的去重值
 */
export async function getAllDistinctValues() {
  try {
    const result: Record<string, unknown> = await _raw.get('/distinct-all')
    return {
      data: {
        factoryNumbers: (result.厂号 as string[]) || [],
        productNames: (result.产品名称 as string[]) || [],
        categories: (result.产品分类 as string[]) || [],
        supplyTypes: (result.供货类型 as string[]) || [],
        locations: (result.产地 as string[]) || [],
        warehouses: (result.仓库 as string[]) || []
      },
      error: null
    }
  } catch (error: unknown) {
    logger.error('批量获取去重值失败:', error)
    return {
      data: {
        factoryNumbers: [],
        productNames: [],
        categories: [],
        supplyTypes: [],
        locations: [],
        warehouses: []
      },
      error: getErrorMessage(error)
    }
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 聚合数据接口（用于 charts 图表展示）
// ─────────────────────────────────────────────────────────────────────────────

export interface AggregatedPoint {
  date: string
  avg_price: number | null
  total_quantity: number | null
  record_count: number
}

export interface AggregatedSeries {
  label: string
  points: AggregatedPoint[]
}

export interface AggregatedDataResponse extends ApiResponse<Record<string, AggregatedPoint[]>> {
  total_series: number
  total_points: number
  filters_applied: {
    startDate?: string
    endDate?: string
    groupBy: string
  }
}

export interface AggregatedQueryParams {
  startDate?: string
  endDate?: string
  factoryNumber?: string
  productName?: string
  category?: string
  supplyType?: string
  location?: string
  warehouse?: string
  groupBy?: 'date' | 'factory' | 'product' | 'all'
}

/**
 * 获取聚合后的市场数据（用于图表展示）
 * 后端直接返回按日期聚合的数据，减少网络传输和前端计算
 */
export async function getAggregatedData(params?: AggregatedQueryParams) {
  try {
    const queryParams: Record<string, string> = {}
    if (params) {
      if (params.startDate) queryParams.startDate = params.startDate
      if (params.endDate) queryParams.endDate = params.endDate
      if (params.factoryNumber) queryParams.factoryNumber = params.factoryNumber
      if (params.productName) queryParams.productName = params.productName
      if (params.category) queryParams.category = params.category
      if (params.supplyType) queryParams.supplyType = params.supplyType
      if (params.location) queryParams.location = params.location
      if (params.warehouse) queryParams.warehouse = params.warehouse
      if (params.groupBy) queryParams.groupBy = params.groupBy
    }

    const result: AggregatedDataResponse = await _raw.get('/aggregated', queryParams)

    const series: AggregatedSeries[] = Object.entries(result.data).map(([label, points]) => ({
      label,
      points: points.map((p) => ({
        date: p.date,
        avg_price: p.avg_price,
        total_quantity: p.total_quantity,
        record_count: p.record_count
      }))
    }))

    return {
      data: series,
      total_series: result.total_series,
      total_points: result.total_points,
      filters_applied: result.filters_applied,
      error: null
    }
  } catch (error: unknown) {
    logger.error('获取聚合数据失败:', error)
    return {
      data: [],
      total_series: 0,
      total_points: 0,
      filters_applied: {},
      error: getErrorMessage(error)
    }
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 导出功能（后端生成 CSV）
// ─────────────────────────────────────────────────────────────────────────────

export interface ExportQueryParams {
  ids?: number[]
  keyword?: string
  productName?: string
  factoryNumber?: string
  category?: string
  supplyType?: string
  location?: string
  warehouse?: string
  priceMin?: number
  priceMax?: number
  quantityMin?: number
  quantityMax?: number
  startDate?: string
  endDate?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

/**
 * 导出产品数据（后端生成 CSV）
 * 保持与前端导出完全一致的格式
 */
export async function exportProducts(
  params?: ExportQueryParams
): Promise<{ error: string | null }> {
  try {
    const queryParams = new URLSearchParams()

    // 选中行 ID（可选）
    if (params?.ids && params.ids.length > 0) {
      queryParams.append('ids', params.ids.join(','))
    }

    // 搜索关键词
    if (params?.keyword) queryParams.append('keyword', params.keyword)

    // 筛选条件
    if (params?.productName) queryParams.append('productName', params.productName)
    if (params?.factoryNumber) queryParams.append('factoryNumber', params.factoryNumber)
    if (params?.category) queryParams.append('category', params.category)
    if (params?.supplyType) queryParams.append('supplyType', params.supplyType)
    if (params?.location) queryParams.append('location', params.location)
    if (params?.warehouse) queryParams.append('warehouse', params.warehouse)

    // 价格范围
    if (params?.priceMin !== undefined) queryParams.append('priceMin', String(params.priceMin))
    if (params?.priceMax !== undefined) queryParams.append('priceMax', String(params.priceMax))

    // 数量范围
    if (params?.quantityMin !== undefined)
      queryParams.append('quantityMin', String(params.quantityMin))
    if (params?.quantityMax !== undefined)
      queryParams.append('quantityMax', String(params.quantityMax))

    // 日期范围
    if (params?.startDate) queryParams.append('startDate', params.startDate)
    if (params?.endDate) queryParams.append('endDate', params.endDate)

    // 排序
    if (params?.sortBy) queryParams.append('sortBy', params.sortBy)
    if (params?.sortOrder) queryParams.append('sortOrder', params.sortOrder)

    const url = `${SQLITE_API_URL}/market-data/export${queryParams.toString() ? '?' + queryParams.toString() : ''}`
    logger.info('导出请求 URL:', url)

    const response = await authFetch(url)

    if (!response.ok) {
      // 尝试从响应体获取后端详细错误信息
      let detail = `HTTP ${response.status}`
      try {
        const errBody = await response.json()
        if (errBody?.detail) detail = errBody.detail
      } catch (error) {
        console.error('[market-data->errBody] request failed:', error)
        /* 响应体非 JSON，使用默认信息 */
      }
      throw new Error(detail)
    }

    // 从响应头获取文件名
    const contentDisposition = response.headers.get('Content-Disposition')
    let filename = `肉交所数据_${dayjs().format('YYYYMMDD_HHmmss')}.csv`

    if (contentDisposition) {
      // 尝试解析 filename*=UTF-8''xxx 格式
      const match = contentDisposition.match(/filename\*?=(?:UTF-8'')?(.+)/i)
      if (match) {
        filename = decodeURIComponent(match[1])
      }
    }

    // 下载文件
    const blob = await response.blob()
    const downloadUrl = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = downloadUrl
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(downloadUrl)

    logger.info(`导出成功: ${filename}`)
    return { error: null }
  } catch (error: unknown) {
    logger.error('导出失败:', error)
    return { error: getErrorMessage(error) }
  }
}
