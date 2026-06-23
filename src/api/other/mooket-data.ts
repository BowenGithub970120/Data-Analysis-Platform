// 注意：此文件路径拼接格式为 `${SQLITE_API_URL}/market-data/mooket/xxx`
// SQLITE_API_URL 只作根前缀，最终路径为 /api/v1/market-data/mooket/...（匹配 DDD 路由）
const SQLITE_API_URL =
  import.meta.env.VITE_MOOKET_DATA_API_URL || import.meta.env.VITE_BEEFO_DATA_API_URL || '/api/v1'

import dayjs from 'dayjs'

import { logger } from '@/utils/logger'
import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'

export interface MooketProductData {
  id?: number
  sku_code: string
  product_category?: string
  origin: string
  feeding_mode: string
  product_name: string
  created_at?: string
  updated_at?: string
}

export interface MooketPriceData {
  id?: number
  sku_code: string
  factory_code: string
  date: string
  price_type: string
  supply_type?: string
  product_category?: string
  spot_price?: number
  change_value?: number
  change_ratio?: number
  compare_date?: string
  created_at?: string
  origin?: string
  feeding_mode?: string
  product_name?: string
}

export interface MooketMacroData {
  id?: number
  factor_id: string
  factor_name: string
  category_path?: string
  product_category?: string
  origin?: string
  feeding_mode?: string
  product_name?: string
  date: string
  metric_value?: number
  unit?: string
  price_type?: string
  compare_date?: string
  change_value?: number
  change_ratio?: number
  source?: string
  raw_json?: string
  updated_at?: string
  sku_code?: string
  factory_code?: string
  spot_price?: number
  supply_type?: string
  macro_source?: string
}

export interface MooketProductQueryParams {
  page?: number
  pageSize?: number
  keyword?: string
  origin?: string
  feedingMode?: string
  productName?: string
  skuCode?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export interface MooketPriceQueryParams {
  page?: number
  pageSize?: number
  keyword?: string
  skuCode?: string
  factoryCode?: string
  origin?: string
  feedingMode?: string
  productCategory?: string
  productName?: string
  part?: string
  priceType?: string
  supplyType?: string
  currencyType?: string
  updatedAt?: string
  startDate?: string
  endDate?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export interface MooketMacroQueryParams {
  page?: number
  pageSize?: number
  keyword?: string
  factorName?: string
  categoryPath?: string
  productCategory?: string
  unit?: string
  priceType?: string
  date?: string
  startDate?: string
  endDate?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export async function getMooketProducts(params?: MooketProductQueryParams) {
  try {
    const queryParams = new URLSearchParams()

    if (params) {
      if (params.page) queryParams.append('page', String(params.page))
      if (params.pageSize) queryParams.append('pageSize', String(params.pageSize))
      if (params.keyword) queryParams.append('keyword', params.keyword)
      if (params.origin) queryParams.append('origin', params.origin)
      if (params.feedingMode) queryParams.append('feedingMode', params.feedingMode)
      if (params.productName) queryParams.append('productName', params.productName)
      if (params.skuCode) queryParams.append('skuCode', params.skuCode)
      if (params.sortBy) queryParams.append('sortBy', params.sortBy)
      if (params.sortOrder) queryParams.append('sortOrder', params.sortOrder)
    }

    const url = `${SQLITE_API_URL}/market-data/mooket/products${queryParams.toString() ? '?' + queryParams.toString() : ''}`
    const response = await authFetch(url)

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()
    return {
      data: result.data || [],
      total: result.total || 0,
      page: result.page || 1,
      pageSize: result.pageSize || 20,
      error: null
    }
  } catch (error: unknown) {
    logger.error('获取牧集产品列表失败:', error)
    return { data: [], total: 0, page: 1, pageSize: 20, error: getErrorMessage(error) }
  }
}

export async function getMooketPrices(params?: MooketPriceQueryParams) {
  try {
    const queryParams = new URLSearchParams()

    if (params) {
      if (params.page) queryParams.append('page', String(params.page))
      if (params.pageSize) queryParams.append('pageSize', String(params.pageSize))
      if (params.keyword) queryParams.append('keyword', params.keyword)
      if (params.skuCode) queryParams.append('skuCode', params.skuCode)
      if (params.factoryCode) queryParams.append('factoryCode', params.factoryCode)
      if (params.origin) queryParams.append('origin', params.origin)
      if (params.feedingMode) queryParams.append('feedingMode', params.feedingMode)
      if (params.productCategory) queryParams.append('productCategory', params.productCategory)
      if (params.productName) queryParams.append('productName', params.productName)
      if (params.part) queryParams.append('part', params.part)
      if (params.priceType) queryParams.append('priceType', params.priceType)
      if (params.supplyType) queryParams.append('supplyType', params.supplyType)
      if (params.currencyType) queryParams.append('currencyType', params.currencyType)
      if (params.updatedAt) queryParams.append('updatedAt', params.updatedAt)
      if (params.startDate) queryParams.append('startDate', params.startDate)
      if (params.endDate) queryParams.append('endDate', params.endDate)
      if (params.sortBy) queryParams.append('sortBy', params.sortBy)
      if (params.sortOrder) queryParams.append('sortOrder', params.sortOrder)
    }

    const url = `${SQLITE_API_URL}/market-data/mooket/prices${queryParams.toString() ? '?' + queryParams.toString() : ''}`
    const response = await authFetch(url)

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()
    return {
      data: result.data || [],
      total: result.total || 0,
      page: result.page || 1,
      pageSize: result.pageSize || 20,
      error: null
    }
  } catch (error: unknown) {
    logger.error('获取牧集价格列表失败:', error)
    return { data: [], total: 0, page: 1, pageSize: 20, error: getErrorMessage(error) }
  }
}

export async function getMooketMacroData(params?: MooketMacroQueryParams) {
  try {
    const queryParams = new URLSearchParams()

    if (params) {
      if (params.page) queryParams.append('page', String(params.page))
      if (params.pageSize) queryParams.append('pageSize', String(params.pageSize))
      if (params.keyword) queryParams.append('keyword', params.keyword)
      if (params.factorName) queryParams.append('factorName', params.factorName)
      if (params.categoryPath) queryParams.append('categoryPath', params.categoryPath)
      if (params.productCategory) queryParams.append('productCategory', params.productCategory)
      if (params.unit) queryParams.append('unit', params.unit)
      if (params.priceType) queryParams.append('priceType', params.priceType)
      if (params.startDate) queryParams.append('startDate', params.startDate)
      if (params.endDate) queryParams.append('endDate', params.endDate)
      if (params.sortBy) queryParams.append('sortBy', params.sortBy)
      if (params.sortOrder) queryParams.append('sortOrder', params.sortOrder)
    }

    const url = `${SQLITE_API_URL}/market-data/mooket/macro-data${queryParams.toString() ? '?' + queryParams.toString() : ''}`
    const response = await authFetch(url)

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()
    return {
      data: result.data || [],
      total: result.total || 0,
      page: result.page || 1,
      pageSize: result.pageSize || 20,
      error: null
    }
  } catch (error: unknown) {
    logger.error('获取牧集宏观数据列表失败:', error)
    return { data: [], total: 0, page: 1, pageSize: 20, error: getErrorMessage(error) }
  }
}

export async function syncMooketMacroData(params?: {
  keyword?: string
  limit?: number
  pageSize?: number
  category?: string
}) {
  try {
    const queryParams = new URLSearchParams()
    if (params?.keyword) queryParams.append('keyword', params.keyword)
    if (params?.limit !== undefined) queryParams.append('limit', String(params.limit))
    if (params?.pageSize) queryParams.append('pageSize', String(params.pageSize))
    if (params?.category) queryParams.append('category', params.category)

    const response = await authFetch(
      `${SQLITE_API_URL}/market-data/mooket/macro-data/sync${queryParams.toString() ? '?' + queryParams.toString() : ''}`,
      {
        method: 'POST'
      }
    )

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('同步牧集宏观数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMooketAllDistinctValues() {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/distinct-all`)

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()
    return {
      data: {
        origins: result.origin || [],
        feedingModes: result.feeding_mode || [],
        productCategories: result.product_category || [],
        productNames: result.product_name || [],
        skuCodes: result.sku_code || [],
        factoryCodes: result.factory_code || [],
        priceTypes: result.price_type || [],
        supplyTypes: result.supply_type || [],
        currencyTypes: result.currency_type || [],
        dates: result.date || [],
        macroFactorNames: result.macro_factor_name || [],
        macroCategoryPaths: result.macro_category_path || [],
        macroUnits: result.macro_unit || [],
        macroDates: result.macro_date || [],
        macroPriceTypes: result.macro_price_type || []
      },
      error: null
    }
  } catch (error: unknown) {
    logger.error('获取牧集去重值失败:', error)
    return {
      data: {
        origins: [],
        feedingModes: [],
        productCategories: [],
        productNames: [],
        skuCodes: [],
        factoryCodes: [],
        priceTypes: [],
        supplyTypes: [],
        currencyTypes: [],
        dates: [],
        macroFactorNames: [],
        macroCategoryPaths: [],
        macroUnits: [],
        macroDates: [],
        macroPriceTypes: []
      },
      error: getErrorMessage(error)
    }
  }
}

export async function exportMooketPricesByIds(items: MooketPriceData[]) {
  try {
    if (!items.length) {
      return { data: [], error: null }
    }

    return { data: items, error: null }
  } catch (error: unknown) {
    logger.error('导出牧集选中数据失败:', error)
    return { data: [], error: getErrorMessage(error) }
  }
}

export async function deleteMooketPrice(id: number) {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/prices/${id}`, {
      method: 'DELETE'
    })

    if (response.status === 404) {
      return { data: null, error: '当前后端暂未提供牧集删除接口' }
    }

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const result = await response.json()
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('删除牧集价格失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function batchDeleteMooketPrices(ids: number[]) {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/prices/batch-delete`, {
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
    logger.error('批量删除牧集价格失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

// ── 登录管理 API ─────────────────────────────────────────────────────────────────

export async function batchDeleteMooketMacro(ids: number[]) {
  try {
    const response = await authFetch(
      SQLITE_API_URL + '/market-data/mooket/macro-data/batch-delete',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids })
      }
    )
    if (!response.ok) throw new Error('HTTP error ' + response.status)
    const result = await response.json()
    return { data: result, error: null }
  } catch (error) {
    logger.error('batchDeleteMooketMacro failed:', error)
    return { data: null, error: String(error) }
  }
}

export interface MooketLoginStatus {
  logged_in: boolean
  message: string
  captured_at?: string
  cookie_count?: number
  localStorage_count?: number
}

export interface QrcodeSession {
  session_id: string
  scan_url: string
  uuid: string
}

export interface QrcodePollResult {
  status: number
  message: string
  logged_in: boolean
}

/** 查询当前登录状态 */
export async function getMooketLoginStatus(): Promise<{
  data: MooketLoginStatus | null
  error: string | null
}> {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/login/status`)
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('查询牧集登录状态失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/** 请求发送短信验证码（保持会话） */
export async function requestMooketSms(
  phone: string
): Promise<{ data: { message: string; session_id?: string } | null; error: string | null }> {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/login/request-sms`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone })
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('请求牧集短信验证码失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/** 完成短信验证码登录 */
export async function completeMooketSms(
  sessionId: string,
  smsCode: string
): Promise<{ data: unknown; error: string | null }> {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/login/complete-sms`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId, sms_code: smsCode })
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('完成牧集短信登录失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/** 创建微信扫码登录会话 */
export async function createMooketQrcode(): Promise<{
  data: QrcodeSession | null
  error: string | null
}> {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/login/qrcode`, {
      method: 'POST'
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('创建牧集扫码会话失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/** 轮询扫码登录状态 */
export async function pollMooketQrcode(
  sessionId: string
): Promise<{ data: QrcodePollResult | null; error: string | null }> {
  try {
    const response = await authFetch(
      `${SQLITE_API_URL}/market-data/mooket/login/qrcode/poll?session_id=${encodeURIComponent(sessionId)}`
    )
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('轮询牧集扫码状态失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/** 关闭扫码会话 */
export async function closeMooketQrcode(
  sessionId: string
): Promise<{ data: unknown; error: string | null }> {
  try {
    const response = await authFetch(
      `${SQLITE_API_URL}/market-data/mooket/login/qrcode/${encodeURIComponent(sessionId)}`,
      {
        method: 'DELETE'
      }
    )
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('关闭牧集扫码会话失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/** 清除登录认证（强制重新登录） */
export async function deleteMooketAuth(): Promise<{ data: unknown; error: string | null }> {
  try {
    const response = await authFetch(`${SQLITE_API_URL}/market-data/mooket/login/auth`, {
      method: 'DELETE'
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('删除牧集认证失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
