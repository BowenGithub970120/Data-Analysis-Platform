import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { createRawApi } from '@/utils/http/api-base'
import { logger } from '@/utils/logger'

const _raw = createRawApi('/api/v1/minerva-price')

// FormData 上传暂保留 authFetch（createRawApi 不支持 multipart/form-data）

// ── Types ──────────────────────────────────────────────────────────────────────

export interface MinervaDataPoint {
  date: string
  index_value: number
  spot_price: number | null
}

export interface MinervaConfig {
  source_path: string
  data_version: number
  row_count: number
}

/** 刷新/配置类写操作的 data 载荷（后端返回的核心字段；允许扩展） */
export interface MinervaActionData {
  row_count?: number
  message?: string
  [key: string]: unknown
}

/** 刷新/配置类写操作的统一响应 */
export interface MinervaActionResponse {
  data?: MinervaActionData
  error?: string
}

export interface MinervaActionResult {
  data: MinervaActionData | null
  error: string | null
}

// ── API Methods ────────────────────────────────────────────────────────────────

export async function importMinervaExcel(file: File): Promise<MinervaActionResult> {
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await authFetch('/api/v1/minerva-price/import', {
      method: 'POST',
      body: formData
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload: MinervaActionResponse = await res.json()
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data ?? null, error: null }
  } catch (error: unknown) {
    logger.error('导入Minerva数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function refreshMinervaData(): Promise<MinervaActionResult> {
  try {
    const payload = await _raw.post<MinervaActionResponse>('/refresh', {})
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data ?? null, error: null }
  } catch (error: unknown) {
    logger.error('刷新Minerva数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMinervaData(): Promise<{
  data: MinervaDataPoint[]
  error: string | null
}> {
  try {
    const payload = await _raw.get<{ data?: MinervaDataPoint[]; error?: string }>('/data')
    if (payload?.error) return { data: [], error: String(payload.error) }
    return { data: payload?.data ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取Minerva数据失败:', error)
    return { data: [], error: getErrorMessage(error) }
  }
}

export async function getMinervaConfig(): Promise<{
  data: MinervaConfig | null
  error: string | null
}> {
  try {
    const payload = await _raw.get<{ data?: MinervaConfig; error?: string }>('/config')
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data ?? null, error: null }
  } catch (error: unknown) {
    logger.error('获取Minerva配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function updateMinervaConfig(sourcePath: string): Promise<MinervaActionResult> {
  try {
    const payload = await _raw.post<MinervaActionResponse>('/config', { source_path: sourcePath })
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data ?? null, error: null }
  } catch (error: unknown) {
    logger.error('更新Minerva配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
