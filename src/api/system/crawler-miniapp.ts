/**
 * 小程序爬虫管理 API
 */
import { authFetch } from '@/utils/http/auth-fetch'

const BASE = '/api/v1/crawler/process'

export interface MiniProgramInfo {
  id: string
  name: string
  emoji: string
  description: string
  enabled: boolean
  api_url: string
  auth_config: Record<string, string>
}

export interface MiniProgramCrawlerStatus {
  running: boolean
  last_run: string | null
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  last_result: Record<string, any> | null
}

export interface MiniProgramCrawlerStats {
  total: number
  today: number
  last_update: string | null
}

export interface MiniProgramConfig {
  enabled: boolean
  schedule: string[]
  crawl_interval: number
  max_pages: number
  page_size: number
  category: string
  miniapps: Record<
    string,
    {
      enabled: boolean
      name: string
      api_url: string
      max_pages?: number
      incremental?: boolean
      auth_config: Record<string, string>
      headers: Record<string, string>
    }
  >
}

/** 获取所有小程序爬虫状态 */
export async function getAllMiniProgramStatus(): Promise<Record<string, MiniProgramCrawlerStatus>> {
  const [listRes, statusRes] = await Promise.all([
    getRegisteredMiniPrograms(),
    authFetch(`${BASE}/status`)
  ])
  if (!statusRes.ok) throw new Error('获取状态失败')
  const json = await statusRes.json()
  const allStatus = (json.data ?? {}) as Record<string, MiniProgramCrawlerStatus>

  const result: Record<string, MiniProgramCrawlerStatus> = {}
  for (const mp of listRes) {
    const key = `wechat_miniapp:${mp.id}`
    result[mp.id] = allStatus[key] ?? { running: false, last_run: null, last_result: null }
  }
  return result
}

/** 获取所有小程序爬虫统计 */
export async function getAllMiniProgramStats(): Promise<Record<string, MiniProgramCrawlerStats>> {
  const [listRes, statsRes] = await Promise.all([
    getRegisteredMiniPrograms(),
    authFetch(`${BASE}/stats/wechat_miniapp`)
  ])
  if (!statsRes.ok) throw new Error('获取统计失败')
  const json = await statsRes.json()
  const raw = (json.data ?? {}) as Partial<MiniProgramCrawlerStats>

  const result: Record<string, MiniProgramCrawlerStats> = {}
  const baseStats: MiniProgramCrawlerStats = {
    total: raw.total ?? 0,
    today: raw.today ?? 0,
    last_update: raw.last_update ?? null
  }
  for (const mp of listRes) {
    result[mp.id] = baseStats
  }
  return result
}

/** 获取小程序爬虫日志 */
export async function getMiniProgramLogs(limit = 200): Promise<string[]> {
  const res = await authFetch(`${BASE}/logs/wechat_miniapp?limit=${limit}`)
  if (!res.ok) throw new Error('获取日志失败')
  const json = await res.json()
  return json.data ?? []
}

/** 获取小程序配置 */
export async function getMiniProgramConfig(): Promise<MiniProgramConfig> {
  const res = await authFetch(`${BASE}/config`)
  if (!res.ok) throw new Error('获取配置失败')
  const json = await res.json()
  return json.wechat_miniapp ?? {}
}

/** 获取已注册的小程序列表（从 CRAWLER_REGISTRY） */
export async function getRegisteredMiniPrograms(): Promise<MiniProgramInfo[]> {
  const res = await authFetch(`${BASE}/mini-program/list`)
  if (!res.ok) throw new Error('获取小程序列表失败')
  const json = await res.json()
  return json.data ?? []
}

/** 创建 WebSocket 日志连接 */
export function createMiniProgramLogWs(
  token: string,
  onMessage: (data: { log?: string; status?: MiniProgramCrawlerStatus }) => void,
  onClose?: (e: CloseEvent) => void,
  onError?: (e: Event) => void
): WebSocket {
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
  const wsUrl = `${protocol}://${location.host}${BASE}/ws/logs/wechat_miniapp`
  const ws = token ? new WebSocket(wsUrl, [`bearer.${token}`]) : new WebSocket(wsUrl)
  ws.onmessage = (e) => {
    try {
      onMessage(JSON.parse(e.data))
    } catch (error) {
      console.error('[crawler-miniapp->ws] error:', error)
    }
  }
  ws.onerror = (e) => onError?.(e)
  ws.onclose = (e) => onClose?.(e)
  return ws
}
