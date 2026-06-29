import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { logger } from '@/utils/logger'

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

export interface UploadResponse {
  rowCount: number
}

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
    const query = new URLSearchParams()
    if (params?.startDate) query.append('start_date', params.startDate)
    if (params?.endDate) query.append('end_date', params.endDate)
    const url = `/api/v1/market-data/overseas/cepea/prices${query.toString() ? '?' + query.toString() : ''}`
    const res = await authFetch(url)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: [], error: String(payload.error) }
    return { data: (payload?.data ?? []) as CepeaPriceRecord[], error: null }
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
    const query = new URLSearchParams()
    if (params?.startDate) query.append('start_date', params.startDate)
    if (params?.endDate) query.append('end_date', params.endDate)
    const url = `/api/v1/market-data/overseas/cepea/cme/prices${query.toString() ? '?' + query.toString() : ''}`
    const res = await authFetch(url)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: [], error: String(payload.error) }
    return { data: (payload?.data ?? []) as CmePriceRecord[], error: null }
  } catch (error: unknown) {
    logger.error('获取CME数据失败:', error)
    return { data: [], error: getErrorMessage(error) }
  }
}
