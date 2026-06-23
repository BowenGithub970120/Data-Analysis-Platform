import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { logger } from '@/utils/logger'

const API_PREFIX = '/api/v1'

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

// ── API Methods ────────────────────────────────────────────────────────────────

export async function importMinervaExcel(file: File) {
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await authFetch(`${API_PREFIX}/minerva-price/import`, {
      method: 'POST',
      body: formData
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data, error: null }
  } catch (error: unknown) {
    logger.error('导入Minerva数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function refreshMinervaData() {
  try {
    const res = await authFetch(`${API_PREFIX}/minerva-price/refresh`, {
      method: 'POST'
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data, error: null }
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
    const res = await authFetch(`${API_PREFIX}/minerva-price/data`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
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
    const res = await authFetch(`${API_PREFIX}/minerva-price/config`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data, error: null }
  } catch (error: unknown) {
    logger.error('获取Minerva配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function updateMinervaConfig(sourcePath: string) {
  try {
    const res = await authFetch(`${API_PREFIX}/minerva-price/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_path: sourcePath })
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    if (payload?.error) return { data: null, error: String(payload.error) }
    return { data: payload?.data, error: null }
  } catch (error: unknown) {
    logger.error('更新Minerva配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
