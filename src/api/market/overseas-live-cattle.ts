import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { createRawApi } from '@/utils/http/api-base'
import { logger } from '@/utils/logger'
import type { ApiResponse } from '@/types/api'

export interface CepeaPriceRecord {
  date: string
  price_brl: number | null
  price_usd: number | null
}

export interface CmePriceRecord {
  date: string
  price: number | null
  volume: number | null
}

const _cepea = createRawApi('/api/v1/market-data/overseas/cepea')
const _cme = createRawApi('/api/v1/market-data/overseas/cepea/cme')

export interface UploadResponse extends ApiResponse<{
  rowCount: number
}> {}

/**
 * 上传 CEPEA 巴西活牛价格 Excel 文件
 */
export async function uploadCepeaData(file: File) {
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await authFetch('/api/v1/market-data/overseas/cepea/upload', {
      method: 'POST',
      body: formData
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data as UploadResponse | null, error: null }
  } catch (error: unknown) {
    logger.error('上传CEPEA数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 查询 CEPEA 巴西活牛价格数据
 */
export async function getCepeaPrices(params?: { startDate?: string; endDate?: string }) {
  try {
    const query: Record<string, string> = {}
    if (params?.startDate) query.start_date = params.startDate
    if (params?.endDate) query.end_date = params.endDate
    const payload = await _cepea.get<{ data?: CepeaPriceRecord[]; error?: string }>(
      '/prices',
      query
    )
    if (payload?.error) return { data: [], error: String(payload.error) }
    return { data: payload?.data ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取CEPEA数据失败:', error)
    return { data: [], error: getErrorMessage(error) }
  }
}

/**
 * 上传 CME 活牛期货价格 Excel 文件
 */
export async function uploadCmeData(file: File) {
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await authFetch('/api/v1/market-data/overseas/cepea/cme/upload', {
      method: 'POST',
      body: formData
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data as UploadResponse | null, error: null }
  } catch (error: unknown) {
    logger.error('上传CME数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

/**
 * 查询 CME 活牛期货价格数据
 */
export async function getCmePrices(params?: { startDate?: string; endDate?: string }) {
  try {
    const query: Record<string, string> = {}
    if (params?.startDate) query.start_date = params.startDate
    if (params?.endDate) query.end_date = params.endDate
    const payload = await _cme.get<{ data?: CmePriceRecord[]; error?: string }>('/prices', query)
    if (payload?.error) return { data: [], error: String(payload.error) }
    return { data: payload?.data ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取CME数据失败:', error)
    return { data: [], error: getErrorMessage(error) }
  }
}
