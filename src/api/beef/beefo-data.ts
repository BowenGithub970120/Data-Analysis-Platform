// 必孚数据 API → 后端路由 /api/v1/beeftochina-data/*
const SQLITE_API_URL = import.meta.env.VITE_BEEFO_DATA_API_URL || '/api/v1/beeftochina-data'

import { logger } from '@/utils/logger'
import { getErrorMessage } from '@/utils/error'
import { createRawApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

const _raw = createRawApi(`${SQLITE_API_URL}`)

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

export interface BeefoChinaProductListResponse extends ApiResponse<BeefoChinaProductData[]> {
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
    const queryParams: Record<string, string> = {}
    if (params) {
      if (params.page) queryParams.page = String(params.page)
      if (params.pageSize) queryParams.pageSize = String(params.pageSize)
      if (params.keyword) queryParams.keyword = params.keyword
      if (params.supplyType) queryParams.supplyType = params.supplyType
      if (params.productCategory) queryParams.productCategory = params.productCategory
      if (params.location) queryParams.location = params.location
      if (params.part) queryParams.part = params.part
      if (params.grade) queryParams.grade = params.grade
      if (params.factoryNumber) queryParams.factoryNumber = params.factoryNumber
      if (params.feedingMethod) queryParams.feedingMethod = params.feedingMethod
      if (params.currencyType) queryParams.currencyType = params.currencyType
      if (params.updatedAt) queryParams.updatedAt = params.updatedAt
      if (params.dateFrom) queryParams.dateFrom = params.dateFrom
      if (params.dateTo) queryParams.dateTo = params.dateTo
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
    const queryParams: Record<string, string> = { page: '1', pageSize: '1' }
    if (params) {
      if (params.keyword) queryParams.keyword = params.keyword
      if (params.supplyType) queryParams.supplyType = params.supplyType
      if (params.productCategory) queryParams.productCategory = params.productCategory
      if (params.location) queryParams.location = params.location
      if (params.part) queryParams.part = params.part
      if (params.grade) queryParams.grade = params.grade
      if (params.factoryNumber) queryParams.factoryNumber = params.factoryNumber
      if (params.feedingMethod) queryParams.feedingMethod = params.feedingMethod
      if (params.currencyType) queryParams.currencyType = params.currencyType
      if (params.updatedAt) queryParams.updatedAt = params.updatedAt
    }

    const result: Record<string, unknown> = await _raw.get('/products', queryParams)

    if (typeof result?.total === 'number') return { data: result.total, error: null }
    if (Array.isArray(result?.data)) return { data: (result.data as unknown[]).length, error: null }
    if (Array.isArray(result)) return { data: (result as unknown[]).length, error: null }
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
    const result = await _raw.get(`/products/${id}`)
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
    const result = await _raw.post('/products', data)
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
    const result = await _raw.put(`/products/${id}`, data)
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
    const result = await _raw.del(`/products/${id}`)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('删除必孚产品失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function batchDeleteBeefoChinaProducts(ids: number[]) {
  try {
    const result = await _raw.post('/products/batch-delete', { ids })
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
    const result: Record<string, unknown> = await _raw.get('/distinct-all')
    return {
      data: {
        supplyTypes: (result.供货类型 as string[]) || [],
        locations: (result.产地 as string[]) || [],
        parts: (result.部位 as string[]) || [],
        grades: (result.等级 as string[]) || [],
        factoryNumbers: (result.厂号 as string[]) || [],
        feedingMethods: (result.饲养方式 as string[]) || [],
        currencyTypes: (result.货币类型 as string[]) || [],
        updatedAtValues: (result.更新时间 as string[]) || []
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
