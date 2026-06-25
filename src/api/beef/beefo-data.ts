// 必孚数据 API → 后端路由 /api/v1/beeftochina-data/*
const SQLITE_API_URL = import.meta.env.VITE_BEEFO_DATA_API_URL || '/api/v1/beeftochina-data'

import { logger } from '@/utils/logger'
import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'

export interface BeefoChinaProductData {
  id?: number
  供货类型: string
  产地: string
  部位: string
  价格?: number
  货币类型: string
  等级?: string
  更新时间: string
  厂号?: string
  饲养方式?: string
}

export interface BeefoChinaProductQueryParams {
  page?: number
  pageSize?: number
  keyword?: string
  supplyType?: string
  productCategory?: string
  location?: string
  part?: string
  grade?: string
  factoryNumber?: string
  feedingMethod?: string
  currencyType?: string
  updatedAt?: string
  dateFrom?: string
  dateTo?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export interface BeefoChinaProductListResponse {
  data: BeefoChinaProductData[]
  total: number
  page: number
  pageSize: number
}

/**
 * 获取必孚产品列表（支持分页和筛选）
 * 兼容模式：如果后端不支持分页参数，会返回所有数据
 */
export async function getBeefoChinaProducts(params?: BeefoChinaProductQueryParams) {
  try {
    // 构建查询参数
    const queryParams = new URLSearchParams()

    if (params) {
      if (params.page) queryParams.append('page', String(params.page))
      if (params.pageSize) queryParams.append('pageSize', String(params.pageSize))
      if (params.keyword) queryParams.append('keyword', params.keyword)
      if (params.supplyType) queryParams.append('supplyType', params.supplyType)
      if (params.productCategory) queryParams.append('productCategory', params.productCategory)
      if (params.location) queryParams.append('location', params.location)
      if (params.part) queryParams.append('part', params.part)
      if (params.grade) queryParams.append('grade', params.grade)
      if (params.factoryNumber) queryParams.append('factoryNumber', params.factoryNumber)
      if (params.feedingMethod) queryParams.append('feedingMethod', params.feedingMethod)
      if (params.currencyType) queryParams.append('currencyType', params.currencyType)
      if (params.updatedAt) queryParams.append('updatedAt', params.updatedAt)
      if (params.dateFrom) queryParams.append('dateFrom', params.dateFrom)
      if (params.dateTo) queryParams.append('dateTo', params.dateTo)
      if (params.sortBy) queryParams.append('sortBy', params.sortBy)
      if (params.sortOrder) queryParams.append('sortOrder', params.sortOrder)
    }

    const url = `${SQLITE_API_URL}/products${queryParams.toString() ? '?' + queryParams.toString() : ''}`

    const response = await authFetch(url)

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()

    // 兼容不同的返回格式
    let data = []
    let total = 0
    let page = params?.page || 1
    let pageSize = params?.pageSize || 20

    if (result.data && Array.isArray(result.data)) {
      data = result.data
      if (result.total !== undefined && result.total !== null) {
        total = result.total
      } else {
        total = data.length
      }
      page = result.page || page
      pageSize = result.pageSize || pageSize
    } else if (Array.isArray(result)) {
      data = result
      total = data.length
    }

    return {
      data,
      total,
      page,
      pageSize,
      error: null
    }
  } catch (error: unknown) {
    logger.error('❌ 获取必孚产品列表失败:', error)
    return { data: [], total: 0, page: 1, pageSize: 20, error: getErrorMessage(error) }
  }
}

/**
 * 获取必孚产品总数
 */
export async function getBeefoChinaProductsCount(
  params?: Omit<BeefoChinaProductQueryParams, 'page' | 'pageSize' | 'sortBy' | 'sortOrder'>
) {
  try {
    const queryParams = new URLSearchParams()

    if (params) {
      if (params.keyword) queryParams.append('keyword', params.keyword)
      if (params.supplyType) queryParams.append('supplyType', params.supplyType)
      if (params.productCategory) queryParams.append('productCategory', params.productCategory)
      if (params.location) queryParams.append('location', params.location)
      if (params.part) queryParams.append('part', params.part)
      if (params.grade) queryParams.append('grade', params.grade)
      if (params.factoryNumber) queryParams.append('factoryNumber', params.factoryNumber)
      if (params.feedingMethod) queryParams.append('feedingMethod', params.feedingMethod)
      if (params.currencyType) queryParams.append('currencyType', params.currencyType)
      if (params.updatedAt) queryParams.append('updatedAt', params.updatedAt)
    }

    // 复用 products 接口拿 total，避免依赖不存在的 /count 路由
    queryParams.append('page', '1')
    queryParams.append('pageSize', '1')

    const url = `${SQLITE_API_URL}/products?${queryParams.toString()}`
    const response = await authFetch(url)

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()

    if (typeof result?.total === 'number') {
      return { data: result.total, error: null }
    }

    if (Array.isArray(result?.data)) {
      return { data: result.data.length, error: null }
    }

    if (Array.isArray(result)) {
      return { data: result.length, error: null }
    }

    return { data: 0, error: null }
  } catch (error: unknown) {
    logger.error('获取必孚产品总数失败:', error)
    return { data: 0, error: getErrorMessage(error) }
  }
}

/**
 * 根据 ID 获取必孚产品
 */
export async function getBeefoChinaProductById(id: number) {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/products/${id}`)
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    const result = await response.json()
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取必孚产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 创建必孚产品
 */
export async function createBeefoChinaProduct(data: Partial<BeefoChinaProductData>) {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/products`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(data)
    })
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    const result = await response.json()
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('创建必孚产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 更新必孚产品
 */
export async function updateBeefoChinaProduct(id: number, data: Partial<BeefoChinaProductData>) {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/products/${id}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(data)
    })
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    const result = await response.json()
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('更新必孚产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 删除必孚产品
 */
export async function deleteBeefoChinaProduct(id: number) {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/products/${id}`, {
      method: 'DELETE'
    })
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    const result = await response.json()
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('删除必孚产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function batchDeleteBeefoChinaProducts(ids: number[]) {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/products/batch-delete`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ ids })
    })

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('批量删除必孚产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 获取指定字段的去重值（复用 distinct-all，本地按字段取）
 */
export async function getBeefoChinaDistinctValues(field: string) {
  try {
    const allResult = await getBeefoChinaAllDistinctValues()
    // allResult.data 的 key 是中文列名（供货类型/产地/部位/等级/厂号/饲养方式/货币类型/更新时间）
    const values = (allResult.data as Record<string, string[]>)[field] || []
    return { data: values, error: null }
  } catch (error: unknown) {
    logger.error(`获取必孚${field}去重值失败:`, error)
    return { data: [], error: getErrorMessage(error) }
  }
}

/**
 * 批量获取所有筛选字段的去重值
 */
export async function getBeefoChinaAllDistinctValues() {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/distinct-all`)
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    const result = await response.json()
    return {
      data: {
        supplyTypes: result.供货类型 || [],
        locations: result.产地 || [],
        parts: result.部位 || [],
        grades: result.等级 || [],
        factoryNumbers: result.厂号 || [],
        feedingMethods: result.饲养方式 || [],
        currencyTypes: result.货币类型 || [],
        updatedAtValues: result.更新时间 || []
      },
      error: null
    }
  } catch (error: unknown) {
    logger.error('批量获取必孚去重值失败:', error)
    return {
      data: {
        supplyTypes: [],
        locations: [],
        parts: [],
        grades: [],
        factoryNumbers: [],
        feedingMethods: [],
        currencyTypes: [],
        updatedAtValues: []
      },
      error: getErrorMessage(error)
    }
  }
}
